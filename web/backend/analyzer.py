import time
import base64
from typing import List, Dict, Any
from models import (
    AnalyzeRequest, AnalyzeResponse, AnalysisData, AnalysisSummary, 
    FileResult, Issue, FileMetrics, CodeFile, Language, Severity, DefectType, DefectSummary
)
from docker_client import DockerClient

class CodeAnalyzer:
    def __init__(self):
        self.docker_client = DockerClient()
    
    async def analyze_files(self, request: AnalyzeRequest) -> AnalyzeResponse:
        """
        分析代码文件 - 使用Docker工具进行5种缺陷检测
        """
        start_time = time.time()
        
        try:
            # 预处理文件内容
            processed_files = self._preprocess_files(request.files)
            
            # 检查Docker API健康状态
            if not self.docker_client.check_docker_api_health():
                return AnalyzeResponse(
                    success=False,
                    error="Docker漏洞检测服务不可用，请确保Docker容器正在运行"
                )
            
            # 调用Docker API进行缺陷分析
            analysis_results = self.docker_client.analyze_code(
                processed_files, 
                request.analysisOptions,
                request.timeLimit
            )
            
            # 构建响应数据
            file_results = []
            total_issues = 0
            error_count = 0
            warning_count = 0
            
            # 缺陷统计
            defect_summary = DefectSummary()
            
            for file in processed_files:
                result = analysis_results.get(file.filePath, {})
                
                # 构建文件结果
                file_result = self._build_file_result(file, result)
                file_results.append(file_result)
                
                # 统计问题数量并记录详细信息
                file_error_count = 0
                file_warning_count = 0
                for issue in file_result.issues:
                    total_issues += 1
                    if issue.severity == Severity.ERROR:
                        error_count += 1
                        file_error_count += 1
                    elif issue.severity == Severity.WARNING:
                        warning_count += 1
                        file_warning_count += 1
                    
                    # 统计缺陷类型
                    if issue.defectType:
                        if issue.defectType == DefectType.UNINIT:
                            defect_summary.uninitCount += 1
                        elif issue.defectType == DefectType.HEAPOOB:
                            defect_summary.heapoobCount += 1
                        elif issue.defectType == DefectType.CONCROOB:
                            defect_summary.concroobCount += 1
                        elif issue.defectType == DefectType.USERINPUT:
                            defect_summary.userinputCount += 1
                        elif issue.defectType == DefectType.UAF:
                            defect_summary.uafCount += 1
                
                # 记录每个文件的统计信息
                print(f"文件 {file.fileName}: {len(file_result.issues)} 个问题 (错误: {file_error_count}, 警告: {file_warning_count})")
            
            # 记录总体统计信息
            print(f"总计: {total_issues} 个问题 (错误: {error_count}, 警告: {warning_count})")
            print(f"缺陷统计: uninit={defect_summary.uninitCount}, heapoob={defect_summary.heapoobCount}, "
                  f"concroob={defect_summary.concroobCount}, userinput={defect_summary.userinputCount}, "
                  f"uaf={defect_summary.uafCount}")
            
            # 计算分析时间
            analysis_time = f"{time.time() - start_time:.1f}s"
            
            # 构建摘要
            summary = AnalysisSummary(
                totalFiles=len(processed_files),
                totalIssues=total_issues,
                errorCount=error_count,
                warningCount=warning_count,
                analysisTime=analysis_time,
                defectSummary=defect_summary
            )
            
            # 构建响应
            data = AnalysisData(
                summary=summary,
                fileResults=file_results
            )
            
            return AnalyzeResponse(success=True, data=data)
            
        except Exception as e:
            return AnalyzeResponse(
                success=False,
                error=f"分析失败: {str(e)}"
            )
    
    def _preprocess_files(self, files: List[CodeFile]) -> List[CodeFile]:
        """
        预处理文件内容
        """
        processed_files = []
        
        for file in files:
            # 检查是否为base64编码
            if self._is_base64_encoded(file.content):
                try:
                    # 解码base64
                    decoded_content = base64.b64decode(file.content).decode('utf-8')
                    file.content = decoded_content
                except Exception:
                    # 如果解码失败，保持原内容
                    pass
            
            processed_files.append(file)
        
        return processed_files
    
    def _is_base64_encoded(self, content: str) -> bool:
        """
        检查内容是否为base64编码
        """
        try:
            # 简单检查：base64编码通常不包含空格和换行符
            if ' ' in content or '\n' in content:
                return False
            
            # 尝试解码
            decoded = base64.b64decode(content)
            re_encoded = base64.b64encode(decoded).decode('utf-8')
            return re_encoded == content
            
        except Exception:
            return False
    

    def _build_file_result(self, file: CodeFile, analysis_result: Dict[str, Any]) -> FileResult:
        """
        构建文件分析结果 - 适配Docker API响应格式
        """
        # Docker API已经返回了处理好的Issue对象列表
        issues = analysis_result.get("issues", [])
        metrics_data = analysis_result.get("metrics", {})
        framework = analysis_result.get("framework", "unknown")
        
        # 构建FileMetrics对象
        try:
            metrics = FileMetrics(
                codeLines=metrics_data.get("codeLines", len([line for line in file.content.split('\n') if line.strip()])),
                commentLines=metrics_data.get("commentLines", 0),
                complexity=metrics_data.get("complexity", 1)
            )
        except Exception as e:
            # 如果构建FileMetrics对象失败，使用默认值
            print(f"警告：构建FileMetrics对象失败，使用默认值: {str(e)}")
            metrics = FileMetrics(
                codeLines=len([line for line in file.content.split('\n') if line.strip()]),
                commentLines=0,
                complexity=1
            )
        
        # 计算文件大小
        file_size = len(file.content.encode('utf-8'))
        
        return FileResult(
            filePath=file.filePath,
            fileName=file.fileName,
            language=file.language,
            framework=framework,
            fileSize=file_size,
            issues=issues,
            metrics=metrics
        )
    