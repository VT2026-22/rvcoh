"""An RV32IM Hart with functional stages and non-pipelined cycle stepping.

L1 hits finish in the current cycle; misses/upgrades stall for the snooping
bus, then retry (§3.3). Without an L1, loads/stores go through Bus to DMEM.
"""

from collections.abc import Generator
from dataclasses import dataclass

from rvcoh.alu import ALU_OPS, WORD_MASK, execute_alu
from rvcoh.alu import signed as _signed
from rvcoh.bus import Bus
from rvcoh.cache import HIT, MISS, Cache
from rvcoh.checker import Checker
from rvcoh.config import STUB_INSTRUCTION_CYCLES
from rvcoh.console import Console
from rvcoh.decoder import Instruction
from rvcoh.decoder import decode as decode_instruction
from rvcoh.memory import DataMemory, InstructionMemory, Memory, MemoryRequest
from rvcoh.miss_classifier import MissClassifier
from rvcoh.snoop_bus import BusRequest, SnoopBus
from rvcoh.stats import Stats

REGISTER_COUNT = 32  # 每個 Hart 的整數 register 數量
INSTRUCTION_SIZE = 4  # 目前只支援 32-bit instruction
SP_REG = 2  # stack pointer
A0_REG = 10  # 第一個參數或回傳值
A1_REG = 11  # 第二個參數
A2_REG = 12  # 第三個參數，write 的 byte 數
A7_REG = 17  # ECALL 的系統呼叫編號
SYSCALL_WRITE = 64  # 平台採用的 write 編號
SYSCALL_EXIT = 93  # 平台採用的 exit 編號
STDOUT_FD = 1  # 目前唯一支援的輸出 fd
MEMORY_WIDTHS = {"LB": 1, "LBU": 1, "SB": 1, "LH": 2, "LHU": 2, "SH": 2, "LW": 4, "SW": 4}


@dataclass
class ExecutionResult:
    """Carry one instruction's intermediate values from execute to write-back."""

    instruction: Instruction  # 本次處理的指令
    next_pc: int  # write-back 時才更新的 PC
    value: int | None = None  # ALU / load 結果、返回位址或 store 資料
    address: int | None = None  # load / store 的有效位址
    exit_code: int | None = None  # ECALL exit 的結束碼，於 write-back 生效
    output: bytes | None = None  # ECALL write 的資料快照，於 write-back 發布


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
        self.hart_id = hart_id
        self.imem = imem
        self.bus = bus  # SnoopBus when this Hart has an L1, otherwise the direct Bus
        self.l1 = l1  # private L1 data cache; None for the golden model
        self.stats = stats
        self.classifier = classifier
        self.checker = checker
        self.console = console if console is not None else Console()
        self.regs = [0] * REGISTER_COUNT  # x0–x31，各 Hart 獨立保存
        self.pc = imem.base_address  # 下一次 fetch 的位址
        self.exited = False  # ECALL exit 後停止執行指令
        self.exit_code: int | None = None  # 尚未 exit 時沒有結束碼
        self.stalled = False  # 等待 DMEM 回應時暫停發出下一條指令
        self.instruction_cycles = STUB_INSTRUCTION_CYCLES.copy()  # 各 Hart 的暫用時序設定
        self.pending_result: ExecutionResult | None = None  # 尚未寫回的指令結果
        self.pending_request: MemoryRequest | BusRequest | None = None  # 正在等待的 DMEM 交易
        self.remaining_cycles = 0  # 目前指令剩餘的基本執行 cycles
        self._execution: Generator[None, int, Instruction] | None = None  # 指令的暫停位置

    @property
    def dmem(self) -> DataMemory:
        """Expose backing memory for inspection; execution accesses it via Bus."""
        return self.bus.memory

    def reset(self, entry_point: int, stack_pointer: int, num_cores: int) -> None:
        """Clear registers and apply the platform's startup register values."""
        self.regs[:] = [0] * REGISTER_COUNT
        self.pc = entry_point & WORD_MASK
        self.write_reg(SP_REG, stack_pointer)
        self.write_reg(A0_REG, self.hart_id)
        self.write_reg(A1_REG, num_cores)
        self.exited = False
        self.exit_code = None
        self.stalled = False
        if self.pending_request is not None:
            self.pending_request.cancelled = True
        if self._execution is not None:
            self._execution.close()
        self._execution = None
        self.pending_result = None
        self.pending_request = None
        self.remaining_cycles = 0
        self.console.pending.pop(self.hart_id, None)  # reset 丟棄本核未換行的尾段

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
                pass  # in-order 且每核等待存取完成，不需額外動作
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
            self.exited = True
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
        """Execute one instruction, not one timed cycle; return it for inspection."""
        if self.pending_result is not None:
            raise ValueError(self._context("cannot use functional step during a timed instruction"))
        if self.exited or self.stalled:
            return None
        if self.l1 is not None:
            raise ValueError(self._context("functional step would bypass the L1; use tick()"))
        word = self.fetch()
        instruction = self.decode(word)
        result = self.execute(instruction)
        result = self.memory_access(result)
        self.write_back(result)
        return instruction

    def tick(self, cycle: int) -> Instruction | None:
        """Resume the instruction generator once for this System cycle."""
        if self.exited or (self.stalled and self.pending_request is None):
            return None
        try:
            if self._execution is None:
                self._execution = self._run_instruction(cycle)
                return next(self._execution)
            return self._execution.send(cycle)
        except StopIteration as completed:
            self._execution = None
            return completed.value
        except Exception:
            self._execution = None  # 拋錯後 generator 已結束，不保留失效的執行位置
            raise

    def _start_instruction(self) -> None:
        """Decode, validate timing and publish the instruction's pending state."""
        instruction = self.decode(self.fetch())
        duration = self.instruction_cycles[instruction.op]
        if type(duration) is not int or duration < 1:
            raise ValueError(self._context("instruction cycles must be a positive integer"))
        self.pending_result = self.execute(instruction)
        self.remaining_cycles = duration

    def _run_instruction(self, cycle: int) -> Generator[None, int, Instruction]:
        """Wait through base execution and DMEM, then commit exactly once."""
        if self.pending_result is None:
            self._start_instruction()
        while self.remaining_cycles > 1:
            self.remaining_cycles -= 1
            cycle = yield  # 暫停至下個 tick，同時取得最新的全域 cycle
        self.remaining_cycles = 0
        if self.pending_result.address is None:
            return self._retire_pending()
        if self.l1 is not None:
            return (yield from self._run_l1_access(cycle))
        self._request_memory(cycle)
        while not self.pending_request.done:
            yield  # Memory 由 System 推進，Hart 只等待完成
        return self._complete_memory()

    def _run_l1_access(self, cycle: int) -> Generator[None, int, Instruction]:
        """Access the L1; after a miss or upgrade, wait for the bus and access it again."""
        result = self.pending_result
        op = "read" if result.instruction.rs2 is None else "write"
        size = MEMORY_WIDTHS[result.instruction.op]
        self._check_data_address(result.address, size)
        value = result.value if op == "write" else None
        access = self.l1.access(result.address, op, size, value, cycle=cycle)
        if self.classifier is not None:
            kind = self.classifier.record_access(result.address, access.kind == MISS)
            self.stats.record_access(self.hart_id, access.kind, kind)
        if access.kind != HIT:
            self.pending_request = self.bus.enqueue(self.hart_id, result.address, op)
            if self.stats is not None:
                self.stats.record_queued(self.hart_id, cycle)
            self.stalled = True
            while not self.pending_request.done:
                cycle = yield  # the bus is filling the line
            self.pending_request = None
            self.stalled = False
            access = self.l1.access(result.address, op, size, value, cycle=cycle)
            if access.kind != HIT:
                raise RuntimeError(self._context("L1 access after the bus transaction missed"))
        if self.checker is not None:
            if op == "write":
                self.checker.record_store(result.address, size, value)
            else:
                self.checker.check_load(self.hart_id, self.pc, result.address, size, access.value)
        if op == "read":
            loaded = access.value
            if result.instruction.op in ("LB", "LH"):
                loaded = _signed(loaded, size * 8)
            result.value = loaded
        return self._retire_pending()

    def _check_data_address(self, address: int, size: int) -> None:
        """Reject a misaligned access or one outside DMEM before touching the L1."""
        self._check_alignment(address, size)
        if address < self.dmem.base_address or address + size > self.dmem.end_address:
            raise IndexError(self._context(f"memory access out of range: 0x{address:08x}"))

    def _request_memory(self, cycle: int) -> None:
        """Issue memory once after the instruction's base execution cycles."""
        result = self.pending_result
        size = MEMORY_WIDTHS[result.instruction.op]
        self._check_alignment(result.address, size)
        value = result.value if result.instruction.rs2 is not None else None
        try:
            self.pending_request = self.bus.request(
                self.hart_id, result.address, size, cycle, value
            )
        except IndexError as error:
            raise IndexError(self._context(str(error))) from error
        self.stalled = True

    def _complete_memory(self) -> Instruction:
        """Consume a completed response without fetching the next instruction."""
        request = self.pending_request
        if request.value is None:
            value = request.result
            if self.pending_result.instruction.op in ("LB", "LH"):
                value = _signed(value, request.size * 8)
            self.pending_result.value = value
        self.pending_request = None
        self.stalled = False
        return self._retire_pending()

    def _retire_pending(self) -> Instruction:
        """Commit a completed instruction and clear its timing state."""
        result = self.pending_result
        self.write_back(result)
        self.pending_result = None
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
            target &= ~1  # JALR 清除目標位址的最低 bit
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
