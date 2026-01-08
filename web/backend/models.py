from typing import List, Optional
from pydantic import BaseModel, validator
from enum import Enum

class Language(str, Enum):
    C = "c"
    CPP = "cpp"
    JAVA = "java"

class CheckLevel(str, Enum):
    STRICT = "strict"
    NORMAL = "normal"
    LOOSE = "loose"

class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"

class DefectType(str, Enum):
    """5种代码缺陷类型"""
    UNINIT = "uninit"           # 未初始化内存使用
    HEAPOOB = "heapoob"         # 堆缓冲区溢出
    CONCROOB = "concroob"       # 具体数组越界访问
    USERINPUT = "userinput"     # 用户输入污点分析
    UAF = "uaf"                 # Use-After-Free 漏洞

class DefectCategory(str, Enum):
    """缺陷分类"""
    MEMORY = "memory"           # 内存相关
    BOUNDS = "bounds"           # 边界检查
    SECURITY = "security"       # 安全相关
    SYSTEM = "system"           # 系统相关

class LineRange(BaseModel):
    """行号范围"""
    start: Optional[int] = None  # 起始行（包含），默认为1
    end: Optional[int] = None    # 结束行（包含），默认为文件末尾
    
    @validator('start')
    def validate_start(cls, v):
        if v is not None and v < 1:
            raise ValueError('起始行必须大于等于1')
        return v
    
    @validator('end')
    def validate_end(cls, v, values):
        if v is not None:
            if v < 1:
                raise ValueError('结束行必须大于等于1')
            start = values.get('start')
            if start is not None and v < start:
                raise ValueError('结束行必须大于等于起始行')
        return v

class CodeFile(BaseModel):
    fileName: str
    filePath: str
    content: str
    language: Language
    lineRange: Optional[LineRange] = None  # 行号范围（可选）

class AnalysisOptions(BaseModel):
    checkLevel: CheckLevel = CheckLevel.NORMAL
    includeWarnings: bool = True
    includeErrors: bool = True

class AnalyzeRequest(BaseModel):
    files: List[CodeFile]
    frameworks: List[str] = []
    analysisOptions: AnalysisOptions = AnalysisOptions()
    projectName: Optional[str] = None  # 用户自定义项目名称
    timeLimit: Optional[int] = None  # 分析时间限制（秒），可选

class Issue(BaseModel):
    id: str
    severity: Severity
    code: str
    description: str
    line: int
    column: int
    message: str
    suggestion: str
    example: str
    ruleId: str
    category: str
    # 新增缺陷类型相关字段
    defectType: Optional[DefectType] = None  # 缺陷类型
    variable: Optional[str] = None           # 相关变量名
    function: Optional[str] = None           # 发生缺陷的函数
    # 特定缺陷类型的额外信息
    allocationSize: Optional[str] = None     # 分配大小（heapoob）
    indexValue: Optional[int] = None         # 索引值（concroob）
    arraySize: Optional[int] = None          # 数组大小（concroob）
    taintedVariable: Optional[str] = None    # 被污染的变量（userinput）
    freedVariable: Optional[str] = None      # 被释放的变量（uaf）
    freeFunction: Optional[str] = None       # 释放函数（uaf）

class FileMetrics(BaseModel):
    codeLines: int
    commentLines: int
    complexity: int

class FileResult(BaseModel):
    filePath: str
    fileName: str
    language: Language
    framework: str
    fileSize: int
    issues: List[Issue]
    metrics: FileMetrics

class DefectSummary(BaseModel):
    """缺陷统计摘要"""
    uninitCount: int = 0      # 未初始化缺陷数量
    heapoobCount: int = 0     # 堆越界缺陷数量
    concroobCount: int = 0    # 数组越界缺陷数量
    userinputCount: int = 0   # 用户输入污点缺陷数量
    uafCount: int = 0         # Use-After-Free缺陷数量

class AnalysisSummary(BaseModel):
    totalFiles: int
    totalIssues: int
    errorCount: int
    warningCount: int
    analysisTime: str
    # 新增缺陷统计
    defectSummary: Optional[DefectSummary] = None

class AnalysisData(BaseModel):
    summary: AnalysisSummary
    fileResults: List[FileResult]

class AnalyzeResponse(BaseModel):
    success: bool
    data: Optional[AnalysisData] = None
    error: Optional[str] = None 