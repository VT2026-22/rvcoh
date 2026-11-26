"""A functional RV32I Hart with five explicit instruction-processing stages."""

from dataclasses import dataclass

from rvcoh.decoder import Instruction
from rvcoh.decoder import decode as decode_instruction
from rvcoh.memory import DataMemory, InstructionMemory, Memory

REGISTER_COUNT = 32  # 每個 Hart 的整數 register 數量
WORD_BITS = 32  # RV32 的 register 位元數
WORD_MASK = (1 << WORD_BITS) - 1  # 保留低 32 bits
INSTRUCTION_SIZE = 4  # 目前只支援 32-bit instruction
SP_REG = 2  # stack pointer
A0_REG = 10  # 第一個參數或回傳值
A1_REG = 11  # 第二個參數
A7_REG = 17  # ECALL 的系統呼叫編號
SYSCALL_EXIT = 93  # 平台採用的 exit 編號
ALU_OPS = {  # 交給 ALU 處理的已支援指令
    "ADD",
    "SUB",
    "SLL",
    "SLT",
    "SLTU",
    "XOR",
    "SRL",
    "SRA",
    "OR",
    "AND",
    "ADDI",
    "SLTI",
    "SLTIU",
    "XORI",
    "ORI",
    "ANDI",
    "SLLI",
    "SRLI",
    "SRAI",
}


def _signed(value: int, bits: int = WORD_BITS) -> int:
    """Interpret an unsigned bit pattern as a signed integer."""
    sign = 1 << (bits - 1)
    return (value ^ sign) - sign


@dataclass
class ExecutionResult:
    """Carry one instruction's intermediate values from execute to write-back."""

    instruction: Instruction  # 本次處理的指令
    next_pc: int  # write-back 時才更新的 PC
    value: int | None = None  # ALU / load 結果、返回位址或 store 資料
    address: int | None = None  # load / store 的有效位址
    exit_code: int | None = None  # ECALL exit 的結束碼，於 write-back 生效


class Hart:
    """Execute the decoder's RV32I subset directly against IMEM and DMEM."""

    def __init__(self, hart_id: int, imem: InstructionMemory, dmem: DataMemory):
        self.hart_id = hart_id
        self.imem = imem
        self.dmem = dmem
        self.regs = [0] * REGISTER_COUNT  # x0–x31，各 Hart 獨立保存
        self.pc = imem.base_address  # 下一次 fetch 的位址
        self.exited = False  # ECALL exit 後停止執行指令
        self.exit_code: int | None = None  # 尚未 exit 時沒有結束碼
        self.stalled = False  # 保留給後續等待交易的狀態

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
                result.exit_code = self._ecall()
                result.next_pc = self.pc  # exit 不返回，保留結束指令的 PC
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
        if result.exit_code is not None:
            self.exit_code = result.exit_code
            self.exited = True
        self.pc = result.next_pc

    def _ecall(self) -> int:
        """Validate the syscall and capture its exit code without changing state."""
        number = self.read_reg(A7_REG)
        if number != SYSCALL_EXIT:
            raise ValueError(self._context(f"unsupported syscall: a7={number}"))
        return self.read_reg(A0_REG)

    def step(self) -> Instruction | None:
        """Execute one instruction, not one timed cycle; return it for inspection."""
        if self.exited or self.stalled:
            return None
        word = self.fetch()
        instruction = self.decode(word)
        result = self.execute(instruction)
        result = self.memory_access(result)
        self.write_back(result)
        return instruction

    def _alu(self, instruction: Instruction) -> int:
        """Evaluate register and immediate arithmetic using 32-bit operands."""
        left = self.read_reg(instruction.rs1)
        right = (
            self.read_reg(instruction.rs2) if instruction.rs2 is not None else instruction.imm
        ) & WORD_MASK
        match instruction.op:
            case "ADD" | "ADDI":
                return left + right
            case "SUB":
                return left - right
            case "SLL" | "SLLI":
                return left << (right & 31)
            case "SLT" | "SLTI":
                return int(_signed(left) < _signed(right))
            case "SLTU" | "SLTIU":
                return int(left < right)
            case "XOR" | "XORI":
                return left ^ right
            case "SRL" | "SRLI":
                return left >> (right & 31)
            case "SRA" | "SRAI":
                return _signed(left) >> (right & 31)
            case "OR" | "ORI":
                return left | right
            case "AND" | "ANDI":
                return left & right
            case _:
                raise ValueError(self._context(f"unsupported operation: {instruction.op}"))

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
        match op:
            case "LB" | "LBU":
                size = 1
            case "LH" | "LHU":
                size = 2
            case "LW":
                size = 4
        self._check_alignment(address, size)
        value = self._read_memory(self.dmem, address, size)
        if op in ("LB", "LH"):
            value = _signed(value, size * 8)
        return value

    def _store(self, op: str, address: int, value: int) -> None:
        """Store the low bytes captured during execute into DMEM."""
        match op:
            case "SB":
                size = 1
            case "SH":
                size = 2
            case "SW":
                size = 4
        self._check_alignment(address, size)
        try:
            self.dmem.write(address, value, size)
        except IndexError as error:
            raise IndexError(self._context(str(error))) from error

    def _read_memory(self, memory: Memory, address: int, size: int) -> int:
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
