"""An RV32IM Hart: functional stages plus a small state machine for timing.

tick() moves one cycle through the states IDLE -> EXECUTE -> (WAIT_BUS) ->
IDLE, or EXITED after ECALL exit; docs/architecture.md has the full table.
L1 hits finish in the current cycle; misses/upgrades wait for the snooping
bus, then access the L1 again (§3.3). Without an L1 (the golden model),
step() runs one whole instruction through the direct Bus and takes no time.
"""

from dataclasses import dataclass

from rvcoh.alu import ALU_OPS, WORD_MASK, execute_alu
from rvcoh.alu import signed as _signed
from rvcoh.bus import Bus
from rvcoh.cache import HIT, MISS, Cache
from rvcoh.checker import Checker
from rvcoh.config import INSTRUCTION_CYCLES
from rvcoh.console import Console
from rvcoh.decoder import Instruction
from rvcoh.decoder import decode as decode_instruction
from rvcoh.memory import DataMemory, InstructionMemory, Memory
from rvcoh.miss_classifier import MissClassifier
from rvcoh.snoop_bus import BusRequest, SnoopBus
from rvcoh.stats import Stats

REGISTER_COUNT = 32  # integer registers per Hart
INSTRUCTION_SIZE = 4  # only 32-bit instructions are supported
SP_REG = 2  # stack pointer
A0_REG = 10  # first argument or return value
A1_REG = 11  # second argument
A2_REG = 12  # third argument: byte count for write
A7_REG = 17  # syscall number for ECALL
SYSCALL_WRITE = 64  # write syscall number (Linux)
SYSCALL_EXIT = 93  # exit syscall number (Linux)
STDOUT_FD = 1  # the only supported output fd
MEMORY_WIDTHS = {"LB": 1, "LBU": 1, "SB": 1, "LH": 2, "LHU": 2, "SH": 2, "LW": 4, "SW": 4}

# Hart states for tick(); the transition table is in docs/architecture.md.
IDLE = "IDLE"  # no instruction in flight; the next tick fetches one
EXECUTE = "EXECUTE"  # counting down the instruction's base cycles
WAIT_BUS = "WAIT_BUS"  # the L1 missed; waiting for the snooping bus
EXITED = "EXITED"  # ECALL exit happened; the Hart never runs again


@dataclass
class ExecutionResult:
    """Carry one instruction's intermediate values from execute to write-back."""

    instruction: Instruction  # the instruction being handled
    next_pc: int  # PC to set at write-back
    value: int | None = None  # ALU / load result, return address or store data
    address: int | None = None  # effective address of a load / store
    exit_code: int | None = None  # ECALL exit code; takes effect at write-back
    output: bytes | None = None  # ECALL write data; published at write-back


class Hart:
    """Fetch from IMEM and send data accesses through the shared bus."""

    def __init__(
        self,
        hart_id: int,
        imem: InstructionMemory,
        bus: Bus | SnoopBus,
        console: Console | None = None,
        l1: Cache | None = None,
        *,
        stats: Stats | None = None,
        classifier: MissClassifier | None = None,
        checker: Checker | None = None,
    ):
        if (stats is None) != (classifier is None):  # every miss is counted with its kind
            raise ValueError("stats and classifier must be given together (or neither)")
        self.hart_id = hart_id
        self.imem = imem
        self.bus = bus  # SnoopBus when this Hart has an L1, otherwise the direct Bus
        self.l1 = l1  # private L1 data cache; None for the golden model
        self.stats = stats
        self.classifier = classifier
        self.checker = checker
        self.console = console if console is not None else Console()
        self.regs = [0] * REGISTER_COUNT  # x0-x31, one set per Hart
        self.pc = imem.base_address  # address of the next fetch
        self.state = IDLE  # where the current instruction is; see the state table
        self.exit_code: int | None = None  # set by ECALL exit
        self.instruction_cycles = INSTRUCTION_CYCLES.copy()  # base cycles per instruction
        self.pending_result: ExecutionResult | None = None  # executed, not yet written back
        self.pending_request: BusRequest | None = None  # the bus request in WAIT_BUS
        self.remaining_cycles = 0  # base cycles left in EXECUTE, this tick included

    @property
    def exited(self) -> bool:
        """True once ECALL exit has been written back (state EXITED)."""
        return self.state == EXITED

    @property
    def stalled(self) -> bool:
        """True while the Hart waits for the snooping bus (state WAIT_BUS)."""
        return self.state == WAIT_BUS

    @property
    def dmem(self) -> DataMemory:
        """Expose backing memory for inspection; execution accesses it via Bus."""
        return self.bus.memory

    def reset(self, entry_point: int, stack_pointer: int, num_cores: int) -> None:
        """Clear registers and apply the platform's startup register values."""
        if self.state == WAIT_BUS:  # D081: the request is already counted; build a new System
            raise RuntimeError(self._context("cannot reset while waiting for the bus"))
        self.regs[:] = [0] * REGISTER_COUNT
        self.pc = entry_point & WORD_MASK
        self.write_reg(SP_REG, stack_pointer)
        self.write_reg(A0_REG, self.hart_id)
        self.write_reg(A1_REG, num_cores)
        self.state = IDLE
        self.exit_code = None
        self.pending_result = None
        self.pending_request = None
        self.remaining_cycles = 0
        self.console.pending.pop(self.hart_id, None)  # reset drops this Hart's unfinished line

    def read_reg(self, index: int) -> int:
        """Read an integer register; x0 always reads as zero."""
        return 0 if index == 0 else self.regs[index]

    def write_reg(self, index: int, value: int) -> None:
        """Write the low 32 bits, ignoring writes to x0."""
        if index != 0:
            self.regs[index] = value & WORD_MASK

    def fetch(self) -> int:
        """Fetch one word from IMEM without advancing PC."""
        self._check_alignment(self.pc, INSTRUCTION_SIZE)
        return self._read_memory(self.imem, self.pc, INSTRUCTION_SIZE)

    def decode(self, word: int) -> Instruction:
        """Decode a fetched word and attach Hart context to errors."""
        try:
            return decode_instruction(word)
        except ValueError as error:
            raise ValueError(self._context(str(error))) from error

    def execute(self, instruction: Instruction) -> ExecutionResult:
        """Compute results and addresses without writing registers or memory."""
        result = ExecutionResult(instruction, (self.pc + INSTRUCTION_SIZE) & WORD_MASK)
        match instruction.op:
            case "LUI":
                result.value = instruction.imm
            case "AUIPC":
                result.value = self.pc + instruction.imm
            case "JAL" | "JALR":
                result.next_pc = self._jump(instruction)
                result.value = self.pc + INSTRUCTION_SIZE
            case "BEQ" | "BNE" | "BLT" | "BGE" | "BLTU" | "BGEU":
                if self._branch_taken(instruction):
                    result.next_pc = (self.pc + instruction.imm) & WORD_MASK
                    self._check_alignment(result.next_pc, INSTRUCTION_SIZE)
            case "LB" | "LH" | "LW" | "LBU" | "LHU" | "SB" | "SH" | "SW":
                result.address = (self.read_reg(instruction.rs1) + instruction.imm) & WORD_MASK
                if instruction.rs2 is not None:
                    result.value = self.read_reg(instruction.rs2)
            case op if op in ALU_OPS:
                result.value = self._alu(instruction)
            case "ECALL":
                self._ecall(result)
            case "EBREAK":
                raise RuntimeError(self._context("EBREAK: breakpoint encountered"))
            case "FENCE":
                pass  # in-order and blocking: nothing to wait for
            case _:
                raise ValueError(self._context(f"unsupported operation: {instruction.op}"))
        return result

    def memory_access(self, result: ExecutionResult) -> ExecutionResult:
        """Perform a load or store; other instructions pass through unchanged."""
        match result.instruction.op:
            case "LB" | "LH" | "LW" | "LBU" | "LHU":
                result.value = self._load(result.instruction.op, result.address)
            case "SB" | "SH" | "SW":
                self._store(result.instruction.op, result.address, result.value)
        return result

    def write_back(self, result: ExecutionResult) -> None:
        """Write rd when present, then advance PC after successful memory access."""
        if result.instruction.rd is not None:
            self.write_reg(result.instruction.rd, result.value)
        if result.output is not None:
            self.console.write(self.hart_id, result.output)
            self.write_reg(A0_REG, len(result.output))
        if result.exit_code is not None:
            self.exit_code = result.exit_code
            self.state = EXITED
            self.console.flush(self.hart_id)
        self.pc = result.next_pc

    def _ecall(self, result: ExecutionResult) -> None:
        """Capture syscall results; only write-back publishes output or exits."""
        number = self.read_reg(A7_REG)
        if number == SYSCALL_EXIT:
            result.exit_code = self.read_reg(A0_REG)
            result.next_pc = self.pc
        elif number == SYSCALL_WRITE:
            fd = self.read_reg(A0_REG)
            if fd != STDOUT_FD:
                raise ValueError(self._context(f"unsupported write fd: {fd}"))
            address, size = self.read_reg(A1_REG), self.read_reg(A2_REG)
            try:  # debug read: no bus traffic, no cache change (platform.md PF-8)
                output = self.bus.debug_read_bytes(self.hart_id, address, size) if size else b""
                result.output = output
            except IndexError as error:
                raise IndexError(self._context(str(error))) from error
        else:
            raise ValueError(self._context(f"unsupported syscall: a7={number}"))

    def step(self) -> Instruction | None:
        """Run one whole instruction with no timing (golden model); return it."""
        if self.state == EXITED:
            return None
        if self.state != IDLE:
            raise ValueError(self._context("cannot use functional step during a timed instruction"))
        if self.l1 is not None:
            raise ValueError(self._context("functional step would bypass the L1; use tick()"))
        word = self.fetch()
        instruction = self.decode(word)
        result = self.execute(instruction)
        result = self.memory_access(result)
        self.write_back(result)
        return instruction

    def tick(self, cycle: int) -> Instruction | None:
        """Advance one cycle (state table in architecture.md); return a retired instruction."""
        if self.state == IDLE:
            self._start_instruction()  # fetch, decode, execute
            self.state = EXECUTE  # a 1-cycle instruction also finishes in this tick
        if self.state == EXECUTE:
            if self.remaining_cycles > 1:
                self.remaining_cycles -= 1
                return None
            self.remaining_cycles = 0
            if self.pending_result.address is None:
                return self._retire_pending()  # -> IDLE, or EXITED after ECALL exit
            return self._access_l1(cycle)  # HIT -> IDLE; MISS / UPGRADE -> WAIT_BUS
        if self.state == WAIT_BUS:
            if not self.pending_request.done:
                return None
            return self._access_l1_again(cycle)  # always a HIT -> IDLE
        return None  # EXITED

    def _start_instruction(self) -> None:
        """Fetch, decode and execute; record the result and its base cycles."""
        instruction = self.decode(self.fetch())
        duration = self.instruction_cycles[instruction.op]
        if type(duration) is not int or duration < 1:
            raise ValueError(self._context("instruction cycles must be a positive integer"))
        self.pending_result = self.execute(instruction)
        self.remaining_cycles = duration

    def _access_l1(self, cycle: int) -> Instruction | None:
        """First L1 access of a load/store: a hit retires, a miss or upgrade asks the bus."""
        if self.l1 is None:
            raise ValueError(self._context("a timed load/store needs an L1; use step() instead"))
        result = self.pending_result
        op, size, value = self._l1_operands(result)
        self._check_data_address(result.address, size)
        access = self.l1.access(result.address, op, size, value, cycle=cycle)
        if self.classifier is not None:
            kind = self.classifier.record_access(result.address, access.kind == MISS)
            self.stats.record_access(self.hart_id, access.kind, kind)
        if access.kind == HIT:
            return self._finish_l1_access(access.value)
        self.pending_request = self.bus.enqueue(self.hart_id, result.address, op)
        if self.stats is not None:
            self.stats.record_queued(self.hart_id, cycle)
        self.state = WAIT_BUS
        return None

    def _access_l1_again(self, cycle: int) -> Instruction:
        """The bus has filled the line: access the L1 again; it must hit (§3.3)."""
        result = self.pending_result
        op, size, value = self._l1_operands(result)
        access = self.l1.access(result.address, op, size, value, cycle=cycle)
        if access.kind != HIT:
            raise RuntimeError(self._context("L1 access after the bus transaction missed"))
        instruction = self._finish_l1_access(access.value)
        self.pending_request = None
        return instruction

    def _l1_operands(self, result: ExecutionResult) -> tuple[str, int, int | None]:
        """Return the L1 operation, access size and store data of a load/store."""
        op = "read" if result.instruction.rs2 is None else "write"
        value = result.value if op == "write" else None
        return op, MEMORY_WIDTHS[result.instruction.op], value

    def _finish_l1_access(self, loaded: int | None) -> Instruction:
        """Report the hit to the checker, keep a load's value, then retire."""
        result = self.pending_result
        op, size, value = self._l1_operands(result)
        if self.checker is not None:
            if op == "write":
                self.checker.record_store(result.address, size, value)
            else:
                self.checker.check_load(self.hart_id, self.pc, result.address, size, loaded)
        if op == "read":
            if result.instruction.op in ("LB", "LH"):
                loaded = _signed(loaded, size * 8)
            result.value = loaded
        return self._retire_pending()

    def _check_data_address(self, address: int, size: int) -> None:
        """Reject a misaligned access or one outside DMEM before touching the L1."""
        self._check_alignment(address, size)
        if address < self.dmem.base_address or address + size > self.dmem.end_address:
            raise IndexError(self._context(f"memory access out of range: 0x{address:08x}"))

    def _retire_pending(self) -> Instruction:
        """Write back the finished instruction and go back to IDLE (or stay EXITED)."""
        result = self.pending_result
        self.write_back(result)  # an ECALL exit moves the state to EXITED
        self.pending_result = None
        if self.state != EXITED:
            self.state = IDLE
        return result.instruction

    def _alu(self, instruction: Instruction) -> int:
        """Evaluate register and immediate arithmetic using 32-bit operands."""
        left = self.read_reg(instruction.rs1)
        right = (
            self.read_reg(instruction.rs2) if instruction.rs2 is not None else instruction.imm
        ) & WORD_MASK
        return execute_alu(instruction.op, left, right)

    def _branch_taken(self, instruction: Instruction) -> bool:
        """Compare registers without changing the architectural state."""
        left = self.read_reg(instruction.rs1)
        right = self.read_reg(instruction.rs2)
        match instruction.op:
            case "BEQ":
                return left == right
            case "BNE":
                return left != right
            case "BLT":
                return _signed(left) < _signed(right)
            case "BGE":
                return _signed(left) >= _signed(right)
            case "BLTU":
                return left < right
            case "BGEU":
                return left >= right

    def _jump(self, instruction: Instruction) -> int:
        """Compute and check the jump target using the original rs1 value."""
        if instruction.op == "JAL":
            target = (self.pc + instruction.imm) & WORD_MASK
        else:
            target = (self.read_reg(instruction.rs1) + instruction.imm) & WORD_MASK
            target &= ~1  # JALR clears the lowest target bit
        self._check_alignment(target, INSTRUCTION_SIZE)
        return target

    def _load(self, op: str, address: int) -> int:
        """Read and extend a DMEM value without writing any register."""
        size = MEMORY_WIDTHS[op]
        self._check_alignment(address, size)
        value = self._read_memory(self.bus, address, size)
        if op in ("LB", "LH"):
            value = _signed(value, size * 8)
        return value

    def _store(self, op: str, address: int, value: int) -> None:
        """Store the low bytes captured during execute into DMEM."""
        size = MEMORY_WIDTHS[op]
        self._check_alignment(address, size)
        try:
            self.bus.write(address, value, size)
        except IndexError as error:
            raise IndexError(self._context(str(error))) from error

    def _read_memory(self, memory: Memory | Bus, address: int, size: int) -> int:
        """Read memory while preserving Hart and PC in access errors."""
        try:
            return memory.read(address, size)
        except IndexError as error:
            raise IndexError(self._context(str(error))) from error

    def _check_alignment(self, address: int, size: int) -> None:
        """Reject an address that is not aligned to the required size."""
        if address % size:
            raise ValueError(self._context(f"misaligned address: 0x{address:08x}, size={size}"))

    def _context(self, message: str) -> str:
        """Attach the current Hart and instruction address to an error."""
        return f"Hart {self.hart_id}, PC=0x{self.pc:08x}: {message}"
