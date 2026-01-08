from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
import uvicorn
import io
from typing import Dict, Any, Optional
from datetime import datetime

from models import AnalyzeRequest, AnalyzeResponse
from analyzer import CodeAnalyzer
from config import settings
from report_generator import ReportGenerator

# 导入用户管理相关模块
from database import create_tables, database_exists
from auth_routes import router as auth_router
from user_routes import router as user_router
from auth_routes import get_current_user
from auth_utils import TokenData
from user_service import UserService
from database import get_db
from sqlalchemy.orm import Session

# 创建FastAPI应用
app = FastAPI(
    title="代码分析API",
    description="基于DeepSeek的代码框架规范性分析系统，支持用户管理和权限控制",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 在生产环境中应该设置具体的域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router)  # 认证相关路由
app.include_router(user_router)  # 用户管理路由

# 可选的用户认证依赖（允许匿名访问）
async def get_current_user_optional(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> Optional[TokenData]:
    """可选的用户认证，允许匿名访问"""
    if not authorization:
        return None
    
    try:
        # 检查Bearer认证格式
        if authorization.startswith("Bearer "):
            token = authorization.replace("Bearer ", "")
            from auth_utils import JWTUtil
            token_data = JWTUtil.verify_token(token)
            
            # 验证会话
            user_service = UserService(db)
            if user_service.is_session_valid(token_data.jti):
                return token_data
        
        return None
    except Exception as e:
        print(f"可选认证失败: {e}")
        return None

# 启动事件：初始化数据库
@app.on_event("startup")
async def startup_event():
    """应用启动时的初始化操作"""
    # 确保数据库表已创建
    create_tables()
    print("数据库表已初始化")
    
    # 检查是否需要创建默认管理员账号
    from sqlalchemy.orm import sessionmaker
    from database import SessionLocal
    
    db = SessionLocal()
    try:
        user_service = UserService(db)
        
        # 检查是否存在管理员账号
        admin_user = user_service.get_user_by_username("admin")
        if not admin_user:
            # 创建默认管理员账号
            from auth_utils import UserRegister
            default_admin = UserRegister(
                username="admin",
                email="admin@example.com",
                password="admin123",  # 满足至少6位字符要求
                full_name="系统管理员",
                role="admin"
            )
            user_service.create_user(default_admin)
            print("已创建默认管理员账号: admin / admin123")
        
        # 检查是否存在测试用户账号
        test_user = user_service.get_user_by_username("user")
        if not test_user:
            # 创建测试用户账号
            from auth_utils import UserRegister
            default_user = UserRegister(
                username="user",
                email="user@example.com", 
                password="user123",  # 满足至少6位字符要求
                full_name="测试用户",
                role="user"
            )
            user_service.create_user(default_user)
            print("已创建测试用户账号: user / user123")
            
    finally:
        db.close()
    
    print("用户管理系统启动完成")

@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时的清理操作"""
    print("应用正在关闭...")

# 创建分析器实例
analyzer = CodeAnalyzer()

@app.get("/")
async def root():
    """
    根路径，返回API信息
    """
    return {
        "message": "代码分析API",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running"
    }

@app.get("/health")
async def health_check():
    """
    健康检查接口
    """
    return {
        "status": "healthy",
        "timestamp": "2024-01-01T00:00:00Z"
    }

@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_code(
    request: AnalyzeRequest,
    current_user: Optional[TokenData] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    代码分析接口
    
    上传代码文件并进行框架规范性分析（自动检测支持的框架）
    支持匿名用户和已登录用户使用，已登录用户的分析历史会被记录
    """
    try:
        # 验证请求数据
        if not request.files:
            raise HTTPException(status_code=400, detail="没有提供文件")
        
        # 检查文件大小限制
        for file in request.files:
            if len(file.content) > 1024 * 1024:  # 1MB限制
                raise HTTPException(
                    status_code=400, 
                    detail=f"文件 {file.fileName} 大小超过1MB限制"
                )
        
        # 记录分析开始时间
        import time
        start_time = time.time()
        
        # 执行分析（系统会自动检测所有支持的框架）
        result = await analyzer.analyze_files(request)
        
        if not result.success:
            raise HTTPException(status_code=500, detail=result.error)
        
        # 计算分析耗时
        analysis_duration = int(time.time() - start_time)
        
        # 如果用户已登录，保存分析历史
        if current_user:
            try:
                user_service = UserService(db)
                
                # 收集框架信息
                frameworks_detected = []
                for file_result in result.data.fileResults:
                    if hasattr(file_result, 'framework') and file_result.framework:
                        if file_result.framework not in frameworks_detected:
                            frameworks_detected.append(file_result.framework)
                
                # 保存分析历史
                # 使用用户自定义的项目名称，如果没有提供则使用默认命名
                user_project_name = request.projectName if request.projectName and request.projectName.strip() else None
                default_project_name = f"分析_{datetime.now().strftime('%Y%m%d_%H%M%S')}"  # 更友好的时间格式
                
                analysis_data = {
                    'project_name': user_project_name or default_project_name,
                    'file_count': result.data.summary.totalFiles,
                    'total_issues': result.data.summary.totalIssues,
                    'error_count': result.data.summary.errorCount,
                    'warning_count': result.data.summary.warningCount,
                    'frameworks_detected': ','.join(frameworks_detected) if frameworks_detected else None,
                    'analysis_duration': analysis_duration
                }
                
                # 创建文件路径到内容和行号范围的映射
                file_content_map = {file.filePath: file.content for file in request.files}
                file_line_range_map = {file.filePath: file.lineRange for file in request.files}
                
                # 构造完整的分析结果（包含文件内容和行号范围）
                full_result = {
                    'summary': {
                        'totalFiles': result.data.summary.totalFiles,
                        'totalIssues': result.data.summary.totalIssues,
                        'errorCount': result.data.summary.errorCount,
                        'warningCount': result.data.summary.warningCount,
                        'analysisTime': result.data.summary.analysisTime
                    },
                    'fileResults': [
                        {
                            'filePath': fr.filePath,
                            'fileName': fr.fileName,
                            'language': fr.language,
                            'framework': fr.framework,
                            'fileSize': fr.fileSize,
                            'content': file_content_map.get(fr.filePath, ''),  # 添加文件内容
                            'lineRange': {
                                'start': file_line_range_map.get(fr.filePath).start,
                                'end': file_line_range_map.get(fr.filePath).end
                            } if file_line_range_map.get(fr.filePath) else None,  # 添加行号范围
                            'issues': [
                                {
                                    'id': issue.id,
                                    'severity': issue.severity,
                                    'code': issue.code,
                                    'description': issue.description,
                                    'line': issue.line,
                                    'column': issue.column,
                                    'message': issue.message,
                                    'suggestion': issue.suggestion,
                                    'example': issue.example,
                                    'ruleId': issue.ruleId,
                                    'category': issue.category
                                } for issue in fr.issues
                            ],
                            'metrics': {
                                'codeLines': fr.metrics.codeLines,
                                'commentLines': fr.metrics.commentLines,
                                'complexity': fr.metrics.complexity
                            } if hasattr(fr, 'metrics') else None
                        } for fr in result.data.fileResults
                    ]
                }
                
                user_service.save_analysis_history(current_user.user_id, analysis_data, full_result)
            except Exception as history_error:
                # 历史记录保存失败不影响分析结果返回
                print(f"保存分析历史失败: {history_error}")
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"服务器内部错误: {str(e)}")

@app.get("/api/analysis-history")
async def get_analysis_history(
    limit: int = 10,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取当前用户的分析历史列表
    """
    try:
        user_service = UserService(db)
        history_list = user_service.get_user_analysis_history(current_user.user_id, limit)
        
        return {
            "success": True,
            "data": history_list
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分析历史失败: {str(e)}")

@app.get("/api/analysis-history/{history_id}")
async def get_analysis_history_detail(
    history_id: int,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取特定分析历史的详细信息
    """
    try:
        user_service = UserService(db)
        history_detail = user_service.get_analysis_history_detail(history_id, current_user.user_id)
        
        if not history_detail:
            raise HTTPException(status_code=404, detail="分析历史不存在或无权访问")
        
        return {
            "success": True,
            "data": history_detail
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分析历史详情失败: {str(e)}")

@app.delete("/api/analysis-history/{history_id}")
async def delete_analysis_history(
    history_id: int,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    删除指定的分析历史记录
    """
    try:
        user_service = UserService(db)
        success = user_service.delete_analysis_history(history_id, current_user.user_id)
        
        if success:
            return {
                "success": True,
                "message": "分析历史已删除"
            }
        else:
            raise HTTPException(status_code=404, detail="分析历史不存在或无权删除")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除分析历史失败: {str(e)}")

@app.get("/api/frameworks")
async def get_supported_frameworks():
    """
    获取支持的框架列表
    """
    frameworks = {
        "c": [
            {"name": "gtk", "description": "GTK+ GUI toolkit"},
            {"name": "qt", "description": "Qt framework"},
            {"name": "win32", "description": "Windows API"},
            {"name": "posix", "description": "POSIX APIs"},
            {"name": "opengl", "description": "OpenGL graphics library"}
        ],
        "cpp": [
            {"name": "boost", "description": "Boost C++ libraries"},
            {"name": "qt", "description": "Qt framework"},
            {"name": "stl", "description": "Standard Template Library"},
            {"name": "opencv", "description": "OpenCV computer vision library"},
            {"name": "eigen", "description": "Eigen linear algebra library"}
        ],
        "java": [
            {"name": "spring", "description": "Spring framework"},
            {"name": "android", "description": "Android framework"},
            {"name": "swing", "description": "Java Swing GUI"},
            {"name": "hibernate", "description": "Hibernate ORM"},
            {"name": "junit", "description": "JUnit testing framework"}
        ]
    }
    
    return {
        "success": True,
        "data": frameworks
    }

@app.get("/api/languages")
async def get_supported_languages():
    """
    获取支持的编程语言列表
    """
    languages = [
        {"code": "c", "name": "C", "extensions": [".c", ".h"]},
        {"code": "cpp", "name": "C++", "extensions": [".cpp", ".cc", ".cxx", ".hpp", ".hxx"]},
        {"code": "java", "name": "Java", "extensions": [".java"]}
    ]
    
    return {
        "success": True,
        "data": languages
    }

@app.get("/api/export-formats")
async def get_export_formats():
    """
    获取支持的报告导出格式（包含可用性状态）
    """
    from report_generator import get_export_formats
    
    formats_info = get_export_formats()
    
    return {
        "success": True,
        "data": formats_info,
        "available_formats": [fmt for fmt, info in formats_info['formats'].items() if info['available']],
        "unavailable_formats": [fmt for fmt, info in formats_info['formats'].items() if not info['available']],
        "missing_dependencies": list(formats_info['dependencies'].keys()) if formats_info['dependencies'] else [],
        "dependencies": formats_info['dependencies']
    }

@app.post("/api/export-report/{format_type}")
async def export_report(
    format_type: str,
    request_data: Dict[str, Any],
    current_user: Optional[TokenData] = Depends(get_current_user_optional)
):
    """
    导出分析报告
    
    支持的格式：pptx, pdf, docx, xlsx, html, json
    """
    try:
        # 验证格式
        from report_generator import get_export_formats
        formats_info = get_export_formats()
        available_formats = formats_info['formats']
        
        if format_type.lower() not in available_formats:
            raise HTTPException(status_code=400, detail=f"不支持的导出格式: {format_type}")
        
        if not available_formats[format_type.lower()]['available']:
            format_info = available_formats[format_type.lower()]
            missing_dep = format_info.get('dependency', 'unknown')
            description = format_info.get('description', '')
            raise HTTPException(
                status_code=400, 
                detail=f"格式 {format_type} 不可用。{description} 安装命令: pip install {missing_dep}"
            )
        
        # 获取分析数据
        analysis_data = request_data.get("analysisData")
        export_options = request_data.get("options", {})
        
        if not analysis_data:
            raise HTTPException(status_code=400, detail="缺少分析数据")
        
        # 生成报告
        generator = ReportGenerator()
        report_bytes = generator.generate_report(analysis_data, format_type, export_options)
        
        # 获取格式信息
        format_info = available_formats[format_type.lower()]
        # 新的文件命名格式：分析名-分析报告
        project_name = analysis_data.get('projectName', '未命名项目')
        
        # 清理文件名中的非法字符
        import re
        safe_project_name = re.sub(r'[<>:"/\\|?*]', '_', project_name)
        filename = f"{safe_project_name}-分析报告{format_info['extension']}"
        
        # 处理中文文件名编码
        import urllib.parse
        encoded_filename = urllib.parse.quote(filename.encode('utf-8'))
        
        # 返回文件流
        # 检查PDF内容类型，如果是HTML内容则调整MIME类型
        report_content = report_bytes.getvalue()
        
        if format_type.lower() == 'pdf':
            # 检查内容是否为HTML
            if report_content.startswith(b'<!DOCTYPE html') or report_content.startswith(b'<html'):
                # 这是HTML内容，需要调整MIME类型和文件名
                return StreamingResponse(
                    io.BytesIO(report_content),
                    media_type='text/html',
                    headers={
                        "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename.replace('.pdf', '.html')}"
                    }
                )
            else:
                # 这是真正的PDF内容
                return StreamingResponse(
                    io.BytesIO(report_content),
                    media_type='application/pdf',
                    headers={
                        "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
                    }
                )
        else:
            # 其他格式正常返回
            return StreamingResponse(
                io.BytesIO(report_content),
                media_type=format_info['mime_type'],
                headers={
                    "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
                }
            )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出报告失败: {str(e)}")

@app.get("/api/analysis-history/{history_id}/export/{format_type}")
async def export_history_report(
    history_id: int,
    format_type: str,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    导出历史分析报告
    """
    try:
        # 验证格式
        from report_generator import get_export_formats
        formats_info = get_export_formats()
        available_formats = formats_info['formats']
        
        if format_type.lower() not in available_formats:
            raise HTTPException(status_code=400, detail=f"不支持的导出格式: {format_type}")
        
        if not available_formats[format_type.lower()]['available']:
            format_info = available_formats[format_type.lower()]
            missing_dep = format_info.get('dependency', 'unknown')
            description = format_info.get('description', '')
            raise HTTPException(
                status_code=400, 
                detail=f"格式 {format_type} 不可用。{description} 安装命令: pip install {missing_dep}"
            )
        
        # 获取历史记录
        user_service = UserService(db)
        history = user_service.get_analysis_history_detail(history_id, current_user.user_id)
        
        if not history:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        # 获取分析数据
        analysis_data = history.get("analysis_result")
        if not analysis_data:
            raise HTTPException(status_code=400, detail="历史记录中没有分析数据")
        
        # 添加项目名称
        analysis_data['projectName'] = history['project_name']
        
        # 生成报告
        generator = ReportGenerator()
        report_bytes = generator.generate_report(analysis_data, format_type, {})
        
        # 获取格式信息  
        format_info = available_formats[format_type.lower()]
        # 历史记录文件命名格式：分析名-分析报告
        project_name = history['project_name']
        
        # 清理文件名中的非法字符
        import re
        safe_project_name = re.sub(r'[<>:"/\\|?*]', '_', project_name)
        filename = f"{safe_project_name}-分析报告{format_info['extension']}"
        
        # 处理中文文件名编码
        import urllib.parse
        encoded_filename = urllib.parse.quote(filename.encode('utf-8'))
        
        # 返回文件流
        # 检查PDF内容类型，如果是HTML内容则调整MIME类型
        report_content = report_bytes.getvalue()
        
        if format_type.lower() == 'pdf':
            # 检查内容是否为HTML
            if report_content.startswith(b'<!DOCTYPE html') or report_content.startswith(b'<html'):
                # 这是HTML内容，需要调整MIME类型和文件名
                return StreamingResponse(
                    io.BytesIO(report_content),
                    media_type='text/html',
                    headers={
                        "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename.replace('.pdf', '.html')}"
                    }
                )
            else:
                # 这是真正的PDF内容
                return StreamingResponse(
                    io.BytesIO(report_content),
                    media_type='application/pdf',
                    headers={
                        "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
                    }
                )
        else:
            # 其他格式正常返回
            return StreamingResponse(
                io.BytesIO(report_content),
                media_type=format_info['mime_type'],
                headers={
                    "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
                }
            )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出历史报告失败: {str(e)}")

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """
    全局异常处理器
    """
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": f"服务器内部错误: {str(exc)}"
        }
    )

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level="info"
    ) 