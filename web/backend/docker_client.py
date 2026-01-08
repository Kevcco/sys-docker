import json
import requests
import time
from typing import List, Dict, Any, Optional
from config import settings
from models import CodeFile, AnalysisOptions, Issue, FileMetrics, Severity, Language, DefectType
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

class DockerClient:
    """Docker工具API客户端，用于调用C/C++漏洞检测服务"""
    
    def __init__(self):
        self.api_url = settings.docker_api_url  # 从配置文件读取
        self.timeout = settings.docker_api_timeout
        self.headers = {
            "Content-Type": "application/json"
        }
        
        # 创建优化的session
        self.session = self._create_optimized_session()
    
    def _create_optimized_session(self):
        """创建优化的HTTP会话"""
        session = requests.Session()
        
        # 配置重试策略
        retry_strategy = Retry(
            total=3,
            status_forcelist=[429, 500, 502, 503, 504],
            backoff_factor=1,
            raise_on_status=False
        )
        
        # 配置HTTP适配器
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=5,
            pool_maxsize=5,
            pool_block=False
        )
        
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    def analyze_code(self, files: List[CodeFile], options: AnalysisOptions, time_limit: Optional[int] = None) -> Dict[str, Any]:
        """
        调用Docker工具API分析C/C++代码
        """
        results = {}
        
        for file in files:
            try:
                print(f"🔍 正在分析文件: {file.fileName}")
                
                # 检查文件语言，只支持C/C++
                if file.language not in [Language.C, Language.CPP]:
                    results[file.filePath] = self._create_unsupported_language_result(file)
                    continue
                
                # 构建分析请求
                analysis_request = self._build_analysis_request(file, options, time_limit)
                
                # 调用Docker API
                response = self._call_docker_api(analysis_request)
                
                # 解析结果
                analysis_result = self._parse_docker_response(response, file)
                
                results[file.filePath] = analysis_result
                
            except Exception as e:
                print(f"[ERR] 分析文件 {file.fileName} 失败: {str(e)}")
                results[file.filePath] = self._create_error_result(file, str(e))
        
        return results
    
    def _build_analysis_request(self, file: CodeFile, options: AnalysisOptions, time_limit: Optional[int] = None) -> Dict[str, Any]:
        """构建Docker API分析请求"""
        
        # 确定语言类型
        language = "c" if file.language == Language.C else "cpp"
        
        # 计算超时时间
        timeout = time_limit if time_limit is not None else 120  # 默认120秒
        checker_timeout = min(timeout // 5, 15)  # 单个检查器超时为总时间的1/5，最多15秒
        
        # 构建配置
        config = {
            # "function": "main",  # 默认分析main函数
            "startLine": 1,
            "endLine": 1000,
            "checkers": ["uninit", "heapoob", "concroob", "userinput", "uaf"],  # 5种缺陷检查器
            "timeout": timeout,  # 用户指定的总超时时间
            "checkerTimeout": checker_timeout,  # 单个检查器超时
            "optimizationLevel": "O0",  # LLVM优化级别
            "keepIntermediateFiles": False,
            "verbose": options.checkLevel.value == "strict",  # 严格模式启用详细输出
            "language": language
        }
        
        return {
            "source_code": file.content,
            "config": config
        }
    
    def _call_docker_api(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """调用Docker API"""
        print(f"🚀 正在调用Docker漏洞检测API...")
        start_time = time.time()
        
        try:
            response = self.session.post(
                f"{self.api_url}/analyze",
                headers=self.headers,
                json=request_data,
                timeout=self.timeout
            )
            
            elapsed_time = time.time() - start_time
            
            if response.status_code != 200:
                raise Exception(f"Docker API调用失败: {response.status_code} - {response.text}")
            
            result = response.json()
            print(f"[OK] Docker API调用成功！用时: {elapsed_time:.2f}秒")
            
            return result
            
        except requests.exceptions.Timeout:
            elapsed_time = time.time() - start_time
            raise Exception(f"[ERR] Docker API请求超时({elapsed_time:.1f}秒)")
            
        except requests.exceptions.ConnectionError:
            elapsed_time = time.time() - start_time
            raise Exception(f"[ERR] 无法连接到Docker API({elapsed_time:.1f}秒)，请确保Docker容器正在运行")
            
        except requests.exceptions.RequestException as e:
            elapsed_time = time.time() - start_time
            raise Exception(f"[ERR] Docker API请求异常({elapsed_time:.1f}秒): {str(e)}")
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            raise Exception(f"[ERR] Docker API调用出错({elapsed_time:.1f}秒): {str(e)}")
    
    def _parse_docker_response(self, response: Dict[str, Any], file: CodeFile) -> Dict[str, Any]:
        """解析Docker API响应"""
        try:
            if not response.get("success", False):
                error_msg = response.get("error", "未知错误")
                return self._create_error_result(file, f"Docker API返回错误: {error_msg}")
            
            # 提取缺陷信息
            # 兼容字符串键或大小写不一致的返回
            raw_bugs = response.get("bugs", {}) or {}
            print(f"[DEBUG] Docker API返回的bugs: {raw_bugs}")
            bugs = {}
            for k, v in raw_bugs.items():
                if isinstance(k, str):
                    bugs[k.lower()] = v or []
                    if v:
                        print(f"[DEBUG] {k}类型缺陷数量: {len(v)}, 第一个bug样本: {v[0] if v else 'None'}")
            summary = response.get("summary", {})
            summary = response.get("summary", {})
            raw_output = response.get("raw_output", "")
            errors = response.get("errors", "")
            
            # 转换缺陷数据为Issue对象
            issues = []
            issue_id_counter = 1
            
            # 处理5种缺陷类型
            defect_types = {
                "uninit": "未初始化内存使用",
                "heapoob": "堆缓冲区溢出",
                "concroob": "具体数组越界访问",
                "userinput": "用户输入污点分析",
                "uaf": "Use-After-Free漏洞"
            }
            
            for defect_type, defect_name in defect_types.items():
                defect_bugs = bugs.get(defect_type, []) or []
                
                for bug in defect_bugs:
                    # 统一规整 bug 数据结构，避免非字典类型导致解析失败
                    if not isinstance(bug, dict):
                        print(f"[DEBUG] Bug不是字典类型: {type(bug)}, 内容: {bug}")
                        bug = {"raw_output": str(bug), "line": 1}
                    else:
                        print(f"[DEBUG] 解析{defect_type}缺陷: line={bug.get('line')}, function={bug.get('function')}, variable={bug.get('variable')}")
                    
                    try:
                        # 根据缺陷类型构建Issue
                        issue = self._build_issue_from_bug(
                            bug, defect_type, defect_name, issue_id_counter, file
                        )
                        print(f"[DEBUG] 构建的Issue: id={issue.id}, line={issue.line}")
                        
                        # 根据用户指定的行号范围过滤缺陷
                        if self._is_in_line_range(issue.line, file.lineRange):
                            issues.append(issue)
                            issue_id_counter += 1
                        else:
                            print(f"[过滤] {issue.id} 行号{issue.line}不在用户指定范围内")
                        
                    except Exception as e:
                        # 仅记录日志并跳过该条目，避免在前端产生大量 PARSE_ERROR 噪声
                        print(f"[WARN] 解析缺陷 {defect_type} 失败并跳过: {str(e)}")
            
            # 构建文件指标
            metrics = self._build_file_metrics(file, summary)
            
            # 检测框架（基于文件内容）
            framework = self._detect_framework_from_content(file)
            
            return {
                "issues": issues,
                "metrics": metrics,
                "framework": framework,
                "raw_output": raw_output,
                "errors": errors,
                "summary": summary
            }
            
        except Exception as e:
            return self._create_error_result(file, f"解析Docker API响应失败: {str(e)}")
    
    def _is_in_line_range(self, line: int, line_range) -> bool:
        """判断行号是否在指定范围内"""
        if not line_range or (line_range.start is None and line_range.end is None):
            return True  # 没有指定范围，全部通过
        
        start = line_range.start if line_range.start is not None else 1  # 默认从第1行开始
        end = line_range.end if line_range.end is not None else float('inf')  # 默认到文件末尾
        
        return start <= line <= end
    
    def _build_issue_from_bug(self, bug: Dict[str, Any], defect_type: str, defect_name: str, 
                             issue_id: int, file: CodeFile) -> Issue:
        """从Docker API的bug数据构建Issue对象"""
        # 兼容性：bug 可能不是 dict（例如返回为字符串或其他类型）
        if not isinstance(bug, dict):
            bug = {"raw_output": str(bug), "line": 1}

        # 确定严重程度
        severity = self._determine_severity(defect_type)
        
        # 构建描述
        description = self._build_description(bug, defect_type, defect_name)
        
        # 构建修复建议
        suggestion = self._build_suggestion(bug, defect_type)
        
        # 构建示例
        example = self._build_example(bug, defect_type)
        
        # 提取特定缺陷类型的额外信息
        extra_fields = self._extract_defect_specific_fields(bug, defect_type)
        
        # 行号安全解析
        line_raw = bug.get("line", 1)
        try:
            line = int(line_raw)
        except Exception:
            line = 1

        # 安全映射缺陷类型到枚举，避免大小写或未知值导致解析失败
        try:
            defect_enum = DefectType[defect_type.upper()]
        except Exception:
            defect_enum = None

        return Issue(
            id=f"{defect_type}_{issue_id:03d}",
            severity=severity,
            code=str(bug.get("raw_output", ""))[:100],  # 截取前100个字符作为代码
            description=description,
            line=line,
            column=1,  # Docker API通常不提供列信息
            message=str(bug.get("raw_output", "")),
            suggestion=suggestion,
            example=example,
            ruleId=f"{defect_type}-rule",
            category=defect_type,
            defectType=defect_enum,
            **extra_fields
        )
    
    def _determine_severity(self, defect_type: str) -> Severity:
        """根据缺陷类型确定严重程度"""
        # 高风险缺陷
        high_risk = ["heapoob", "uaf", "concroob"]
        if defect_type in high_risk:
            return Severity.ERROR
        
        # 中等风险缺陷
        medium_risk = ["uninit", "userinput"]
        if defect_type in medium_risk:
            return Severity.WARNING
        
        return Severity.WARNING
    
    def _build_description(self, bug: Dict[str, Any], defect_type: str, defect_name: str) -> str:
        """构建缺陷描述"""
        base_desc = f"{defect_name}"
        
        # 根据缺陷类型添加具体信息
        if defect_type == "uninit":
            variable = bug.get("variable", "未知变量")
            return f"{base_desc}: 变量 '{variable}' 未初始化就被使用"
        
        elif defect_type == "heapoob":
            variable = bug.get("variable", "未知变量")
            allocation_size = bug.get("allocation_size", "未知")
            return f"{base_desc}: 变量 '{variable}' 分配大小为 {allocation_size} 时发生越界访问"
        
        elif defect_type == "concroob":
            variable = bug.get("variable", "未知变量")
            index_value = bug.get("index_value", "未知")
            array_size = bug.get("array_size", "未知")
            return f"{base_desc}: 数组 '{variable}' 索引 {index_value} 超出数组大小 {array_size}"
        
        elif defect_type == "userinput":
            tainted_var = bug.get("tainted_variable", "未知变量")
            return f"{base_desc}: 变量 '{tainted_var}' 包含未验证的用户输入"
        
        elif defect_type == "uaf":
            freed_var = bug.get("freed_variable", "未知变量")
            free_func = bug.get("free_function", "free")
            return f"{base_desc}: 变量 '{freed_var}' 在调用 {free_func}() 后仍被使用"
        
        return base_desc
    
    def _build_suggestion(self, bug: Dict[str, Any], defect_type: str) -> str:
        """构建修复建议"""
        suggestions = {
            "uninit": "在使用变量前确保对其进行初始化",
            "heapoob": "检查数组边界，确保索引在有效范围内",
            "concroob": "验证数组索引，添加边界检查",
            "userinput": "对用户输入进行验证和清理",
            "uaf": "避免在释放内存后继续使用指针"
        }
        return suggestions.get(defect_type, "请参考相关安全编程规范")
    
    def _build_example(self, bug: Dict[str, Any], defect_type: str) -> str:
        """构建修复示例"""
        examples = {
            "uninit": "int x = 0;  // 正确初始化\nreturn x;",
            "heapoob": "if (index < size) {\n    array[index] = value;\n}",
            "concroob": "if (i >= 0 && i < array_size) {\n    arr[i] = value;\n}",
            "userinput": "if (validate_input(user_input)) {\n    process_input(user_input);\n}",
            "uaf": "free(ptr);\nptr = NULL;  // 避免悬空指针"
        }
        return examples.get(defect_type, "")
    
    def _extract_defect_specific_fields(self, bug: Dict[str, Any], defect_type: str) -> Dict[str, Any]:
        """提取特定缺陷类型的额外字段"""
        extra_fields = {}
        
        # 通用字段
        extra_fields["variable"] = bug.get("variable")
        extra_fields["function"] = bug.get("function")
        
        # 特定缺陷类型的字段
        if defect_type == "heapoob":
            extra_fields["allocationSize"] = bug.get("allocation_size")
            extra_fields["indexSize"] = bug.get("index_size")
        elif defect_type == "concroob":
            extra_fields["indexValue"] = bug.get("index_value")
            extra_fields["arraySize"] = bug.get("array_size")
        elif defect_type == "userinput":
            extra_fields["taintedVariable"] = bug.get("tainted_variable")
            extra_fields["sizeValue"] = bug.get("size_value")
        elif defect_type == "uaf":
            extra_fields["freedVariable"] = bug.get("freed_variable")
            extra_fields["freeFunction"] = bug.get("free_function")
        
        return extra_fields
    
    def _build_file_metrics(self, file: CodeFile, summary: Dict[str, Any]) -> FileMetrics:
        """构建文件指标"""
        lines = file.content.split('\n')
        code_lines = len([line for line in lines if line.strip() and not line.strip().startswith('//')])
        comment_lines = len([line for line in lines if line.strip().startswith('//')])
        
        return FileMetrics(
            codeLines=code_lines,
            commentLines=comment_lines,
            complexity=1  # 简化处理，实际可以基于代码结构计算
        )
    
    def _detect_framework_from_content(self, file: CodeFile) -> str:
        """从文件内容检测框架"""
        content = file.content.lower()
        
        if file.language == Language.C:
            if any(keyword in content for keyword in ['gtk', 'g_object', 'glib']):
                return 'gtk'
            elif any(keyword in content for keyword in ['qt', 'qobject', 'qwidget']):
                return 'qt'
            elif any(keyword in content for keyword in ['win32', 'windows.h', 'winapi']):
                return 'win32'
            elif any(keyword in content for keyword in ['opengl', 'gl.h', 'glu.h']):
                return 'opengl'
            else:
                return 'standard-c'
        
        elif file.language == Language.CPP:
            if any(keyword in content for keyword in ['boost::', 'boost/', '#include <boost']):
                return 'boost'
            elif any(keyword in content for keyword in ['qt', 'qobject', 'qwidget']):
                return 'qt'
            elif any(keyword in content for keyword in ['std::', '#include <vector>', '#include <string>']):
                return 'stl'
            elif any(keyword in content for keyword in ['opencv', 'cv::', '#include <opencv']):
                return 'opencv'
            else:
                return 'standard-cpp'
        
        return 'unknown'
    
    def _create_error_result(self, file: CodeFile, error_message: str) -> Dict[str, Any]:
        """创建错误结果"""
        return {
            "issues": [
                Issue(
                    id="docker_error_001",
                    severity=Severity.ERROR,
                    code="DOCKER_API_ERROR",
                    description="Docker API调用失败",
                    line=1,
                    column=1,
                    message=error_message,
                    suggestion="请检查Docker容器是否正在运行",
                    example="",
                    ruleId="docker-error",
                    category="system"
                )
            ],
            "metrics": FileMetrics(
                codeLines=len([line for line in file.content.split('\n') if line.strip()]),
                commentLines=0,
                complexity=1
            ),
            "framework": "unknown",
            "raw_output": "",
            "errors": error_message,
            "summary": {}
        }
    
    def _create_unsupported_language_result(self, file: CodeFile) -> Dict[str, Any]:
        """创建不支持语言的结果"""
        return {
            "issues": [
                Issue(
                    id="unsupported_lang_001",
                    severity=Severity.WARNING,
                    code="UNSUPPORTED_LANGUAGE",
                    description=f"不支持的语言类型: {file.language.value}",
                    line=1,
                    column=1,
                    message="Docker漏洞检测工具仅支持C/C++语言",
                    suggestion="请上传C或C++源代码文件",
                    example="",
                    ruleId="unsupported-lang",
                    category="system"
                )
            ],
            "metrics": FileMetrics(
                codeLines=0,
                commentLines=0,
                complexity=1
            ),
            "framework": "unknown",
            "raw_output": "",
            "errors": f"不支持的语言类型: {file.language.value}",
            "summary": {}
        }
    
    def check_docker_api_health(self) -> bool:
        """检查Docker API健康状态"""
        try:
            response = self.session.get(
                f"{self.api_url}/health",
                timeout=5
            )
            return response.status_code == 200
        except Exception as e:
            print(f"[ERR] Docker API健康检查失败: {str(e)}")
            return False
