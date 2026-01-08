"""
报告生成器模块
支持多种格式的代码分析报告导出：PPT、PDF、Word、Excel、HTML、JSON
"""

import json
import io
from datetime import datetime
from typing import Dict, Any

# HTML导出始终可用
HTML_AVAILABLE = True

# 记录缺失的依赖
MISSING_DEPENDENCIES = []

class ReportGenerator:
    def __init__(self):
        self.current_time = datetime.now()
    
    def generate_report(self, data: Dict[str, Any], format_type: str, options: Dict[str, Any] = None) -> io.BytesIO:
        """
        生成指定格式的报告
        
        Args:
            data: 报告数据
            format_type: 报告格式 ('pdf' 或 'json')
            options: 生成选项
        
        Returns:
            生成的报告文件流
        """
        if options is None:
            options = {}
            
        format_type = format_type.lower()
        
        # 检查格式可用性（支持HTML、JSON）
        format_availability = {
            'html': HTML_AVAILABLE,
            'json': True  # JSON不需要额外依赖
        }
        

        
        if format_type not in format_availability:
            raise ValueError(f"不支持的报告格式: {format_type}，仅支持: html, json")
        
        if not format_availability[format_type]:
            raise ImportError(f"无法生成{format_type.upper()}格式报告，格式不可用")
        
        generators = {
            'html': self._generate_html,
            'json': self._generate_json
        }
            
        return generators[format_type](data, options)
    

    

    
    def _get_code_context(self, file_content: str, line_number: int, context_lines: int = 3) -> list:
        """获取指定行号的代码上下文（前后各3行）"""
        if not file_content or line_number <= 0:
            return []
        
        lines = file_content.split('\n')
        target_line = line_number - 1  # 转换为0索引
        
        if target_line < 0 or target_line >= len(lines):
            return []
        
        start_line = max(0, target_line - context_lines)
        end_line = min(len(lines) - 1, target_line + context_lines)
        
        context_lines_data = []
        for i in range(start_line, end_line + 1):
            context_lines_data.append({
                'number': i + 1,
                'content': lines[i],
                'is_error_line': i == target_line
            })
        
        return context_lines_data
    
    def _generate_html(self, data: Dict[str, Any], options: Dict[str, Any]) -> io.BytesIO:
        """生成HTML报告（和缺陷分析页面完全一致的样式）"""
        
        # 获取项目名称和摘要
        project_name = data.get('projectName', '未命名项目')
        summary = data.get('summary', {})
        file_results = data.get('fileResults', [])
        
        # 计算统计信息（与前端同步：只展示总问题数与五类缺陷统计）
        total_files = summary.get('totalFiles', 0)
        total_issues = summary.get('totalIssues', 0)
        defect_summary = summary.get('defectSummary', {}) or {}
        uninit_count = defect_summary.get('uninitCount', 0)
        heapoob_count = defect_summary.get('heapoobCount', 0)
        concroob_count = defect_summary.get('concroobCount', 0)
        userinput_count = defect_summary.get('userinputCount', 0)
        uaf_count = defect_summary.get('uafCount', 0)
        
        # HTML模板（使用和前端完全相同的样式）
        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>代码缺陷分析报告 - {project_name}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f7fa;
            padding: 20px;
        }}
        
        .report-container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
            overflow: hidden;
        }}
        
        .report-header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }}
        
        .report-title {{
            font-size: 28px;
            font-weight: 600;
            margin-bottom: 10px;
        }}
        
        .report-subtitle {{
            font-size: 16px;
            opacity: 0.9;
        }}
        
        .report-content {{
            padding: 30px;
        }}
        
        .summary-section {{
            margin-bottom: 40px;
        }}
        
        .section-title {{
            font-size: 20px;
            font-weight: 600;
            color: #2c3e50;
            margin-bottom: 20px;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }}
        
        .summary-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        
        .summary-card {{
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
            color: white;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
        }}
        
        .summary-card.files {{
            background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
        }}
        
        .summary-card.issues {{
            background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
        }}
        
        .defect-types {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
            gap: 12px;
            margin-top: 12px;
        }}
        .defect-type-card {{
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            padding: 12px;
            background: #fff;
        }}
        .defect-type-name {{
            font-weight: 600;
            color: #334155;
            margin-bottom: 4px;
        }}
        .defect-type-count {{
            color: #475569;
        }}
        
        .summary-number {{
            font-size: 32px;
            font-weight: bold;
            display: block;
            margin-bottom: 5px;
        }}
        
        .summary-label {{
            font-size: 14px;
            opacity: 0.9;
        }}
        
        .files-section {{
            margin-bottom: 30px;
        }}
        
        .file-card {{
            border: 1px solid #e1e8ed;
            border-radius: 8px;
            margin-bottom: 20px;
            overflow: hidden;
        }}
        
        .file-header {{
            background: #f8f9fa;
            padding: 15px 20px;
            border-bottom: 1px solid #e1e8ed;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        
        .file-name {{
            font-weight: 600;
            color: #2c3e50;
            font-size: 16px;
        }}
        
        .file-stats {{
            display: flex;
            gap: 10px;
        }}
        
        .range-tag {{
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 500;
            background: rgba(16, 185, 129, 0.1);
            color: #059669;
            border: 1px solid rgba(16, 185, 129, 0.3);
        }}
        
        .stat-tag {{
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 500;
        }}
        
        .stat-tag.error {{
            background: #fee2e2;
            color: #dc2626;
        }}
        
        .stat-tag.warning {{
            background: #fef3c7;
            color: #d97706;
        }}
        
        .issues-list {{
            padding: 0;
        }}
        
        .issue-item {{
            padding: 20px;
            border-bottom: 1px solid #f1f5f9;
        }}
        
        .issue-item:last-child {{
            border-bottom: none;
        }}
        
        .issue-header {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 10px;
        }}
        
        .severity-badge {{
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
        }}
        
        .severity-badge.error {{
            background: #fecaca;
            color: #dc2626;
        }}
        
        .severity-badge.warning {{
            background: #fed7aa;
            color: #ea580c;
        }}
        
        .issue-code {{
            font-family: 'Courier New', monospace;
            background: #f1f5f9;
            padding: 2px 6px;
            border-radius: 3px;
            font-size: 12px;
            color: #64748b;
        }}
        
        .issue-location {{
            color: #64748b;
            font-size: 12px;
            background: #f1f5f9;
            padding: 2px 8px;
            border-radius: 3px;
            font-weight: 500;
        }}
        
        .issue-description {{
            font-size: 15px;
            color: #1e293b;
            margin-bottom: 12px;
            line-height: 1.5;
        }}
        
        .issue-details {{
            background: #f8fafc;
            padding: 12px;
            border-radius: 6px;
            margin-bottom: 12px;
        }}
        
        .issue-details-title {{
            font-weight: 600;
            color: #475569;
            font-size: 13px;
            margin-bottom: 6px;
        }}
        
        .issue-details-content {{
            color: #64748b;
            font-size: 14px;
        }}
        
        .issue-suggestion {{
            background: #f0f9ff;
            border-left: 4px solid #0ea5e9;
            padding: 12px;
            margin-bottom: 12px;
        }}
        
        .issue-suggestion-title {{
            font-weight: 600;
            color: #0c4a6e;
            font-size: 13px;
            margin-bottom: 6px;
        }}
        
        .issue-suggestion-content {{
            color: #0369a1;
            font-size: 14px;
        }}
        
        .issue-example {{
            background: #f0fdf4;
            border-left: 4px solid #22c55e;
            padding: 12px;
        }}
        
        .issue-example-title {{
            font-weight: 600;
            color: #166534;
            font-size: 13px;
            margin-bottom: 6px;
        }}
        
        .issue-example-code {{
            font-family: 'Courier New', monospace;
            background: #dcfce7;
            padding: 8px;
            border-radius: 4px;
            font-size: 13px;
            color: #166534;
            white-space: pre-wrap;
            overflow-x: auto;
        }}
        
        /* 源码上下文样式 */
        .code-context-section {{
            margin-top: 12px;
            padding: 12px;
            background: rgba(16, 185, 129, 0.05);
            border-radius: 8px;
            border: 1px solid rgba(16, 185, 129, 0.2);
        }}
        
        .code-context-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 10px;
            padding-bottom: 8px;
            border-bottom: 1px solid rgba(16, 185, 129, 0.2);
        }}
        
        .code-context-title {{
            font-weight: 600;
            color: #059669;
            font-size: 14px;
        }}
        
        .code-context-line-tag {{
            font-size: 12px;
            color: #64748b;
            background: #f1f5f9;
            padding: 2px 8px;
            border-radius: 3px;
        }}
        
        .code-context-container {{
            background: #f9fafb;
            border-radius: 6px;
            padding: 8px;
            overflow-x: auto;
            font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
        }}
        
        .context-line {{
            display: flex;
            padding: 4px 8px;
            min-height: 24px;
            line-height: 24px;
        }}
        
        .context-line.error-line {{
            background-color: rgba(239, 68, 68, 0.1);
            border-left: 3px solid #ef4444;
            padding-left: 5px;
            font-weight: 600;
        }}
        
        .context-line-number {{
            display: inline-block;
            min-width: 40px;
            text-align: right;
            color: #9ca3af;
            font-size: 12px;
            margin-right: 12px;
            user-select: none;
            flex-shrink: 0;
        }}
        
        .error-line .context-line-number {{
            color: #ef4444;
            font-weight: 600;
        }}
        
        .context-line-content {{
            color: #374151;
            font-size: 13px;
            white-space: pre;
            flex: 1;
        }}
        
        .error-line .context-line-content {{
            color: #dc2626;
        }}
        
        .no-issues {{
            text-align: center;
            padding: 60px 20px;
            color: #64748b;
        }}
        
        .no-issues-icon {{
            font-size: 48px;
            margin-bottom: 20px;
        }}
        
        @media print {{
            body {{
                background: white;
                padding: 0;
            }}
            
            .report-container {{
                box-shadow: none;
                border-radius: 0;
            }}
            
            .summary-grid {{
                grid-template-columns: repeat(4, 1fr);
            }}
        }}
    </style>
</head>
<body>
    <div class="report-container">
        <div class="report-header">
            <h1 class="report-title">代码缺陷分析报告</h1>
            <p class="report-subtitle">项目：{project_name} | 生成时间：{self.current_time.strftime('%Y年%m月%d日 %H:%M')}</p>
        </div>
        
        <div class="report-content">
            <div class="summary-section">
                <h2 class="section-title">📊 分析概览</h2>
                <div class="summary-grid">
                    <div class="summary-card files">
                        <span class="summary-number">{total_files}</span>
                        <span class="summary-label">分析文件数</span>
                    </div>
                    <div class="summary-card issues">
                        <span class="summary-number">{total_issues}</span>
                        <span class="summary-label">发现问题数</span>
                    </div>
                </div>
                <div class="defect-types">
                    <div class="defect-type-card">
                        <div class="defect-type-name">未初始化（UNINIT）</div>
                        <div class="defect-type-count">{uninit_count} 个</div>
                    </div>
                    <div class="defect-type-card">
                        <div class="defect-type-name">堆越界（HEAPOOB）</div>
                        <div class="defect-type-count">{heapoob_count} 个</div>
                    </div>
                    <div class="defect-type-card">
                        <div class="defect-type-name">数组越界（CONCROOB）</div>
                        <div class="defect-type-count">{concroob_count} 个</div>
                    </div>
                    <div class="defect-type-card">
                        <div class="defect-type-name">输入污点（USERINPUT）</div>
                        <div class="defect-type-count">{userinput_count} 个</div>
                    </div>
                    <div class="defect-type-card">
                        <div class="defect-type-name">释放后使用（UAF）</div>
                        <div class="defect-type-count">{uaf_count} 个</div>
                    </div>
                </div>
            </div>
            
            <div class="files-section">
                <h2 class="section-title">🔍 问题详情</h2>"""
        
        # 如果没有问题，显示恭喜信息
        if not any(file_result.get('issues') for file_result in file_results):
            html_content += """
                <div class="no-issues">
                    <div class="no-issues-icon">🎉</div>
                    <h3>恭喜！未发现代码问题</h3>
                    <p>您的代码质量很好，没有发现明显的问题。</p>
                </div>"""
        else:
            # 显示每个文件的问题
            for file_result in file_results:
                issues = file_result.get('issues', [])
                if not issues:
                    continue
                
                file_name = file_result.get('fileName', '未知文件')
                line_range = file_result.get('lineRange')
                # 与前端同步：不再区分错误/警告，这里不展示
                
                html_content += f"""
                <div class="file-card">
                    <div class="file-header">
                        <div class="file-name">📄 {file_name}</div>
                        <div class="file-stats">"""
                
                # 显示行号范围（如果有）
                if line_range and (line_range.get('start') or line_range.get('end')):
                    start = line_range.get('start') or 1
                    end = line_range.get('end') or '末'
                    html_content += f'<span class="range-tag">🎯 {start}-{end}行</span>'
                
                # 这里可展示文件问题总数
                html_content += f'<span class="stat-tag">{len(issues)} 缺陷</span>'
                
                html_content += """
                        </div>
                    </div>
                    <div class="issues-list">"""
                
                # 获取文件内容用于生成源码上下文
                file_content = file_result.get('content', '')
                
                # 显示每个问题
                for issue in issues:
                    defect_type = (issue.get('defectType') or '').upper()
                    defect_name_map = {
                        'UNINIT': '未初始化',
                        'HEAPOOB': '堆越界',
                        'CONCROOB': '数组越界',
                        'USERINPUT': '输入污点',
                        'UAF': '释放后使用'
                    }
                    defect_text = defect_name_map.get(defect_type, '缺陷')
                    code = issue.get('code', 'UNKNOWN')
                    description = issue.get('description', '未知问题')
                    message = issue.get('message', '')
                    line = issue.get('line', 0)
                    func_name = issue.get('function')
                    variable = issue.get('variable')
                    allocation_size = issue.get('allocationSize')
                    index_value = issue.get('indexValue')
                    array_size = issue.get('arraySize')
                    tainted_variable = issue.get('taintedVariable')
                    freed_variable = issue.get('freedVariable')
                    free_function = issue.get('freeFunction')
                    
                    html_content += f"""
                        <div class="issue-item">
                            <div class="issue-header">
                                <span class="severity-badge">{defect_text}</span>
                                <span class="issue-code">{code}</span>
                                <span class="issue-location">第 {line} 行</span>
                            </div>
                            <div class="issue-description">{description}</div>"""
                    
                    # 关键字段（按缺陷类型显示）
                    details_rows = []
                    if func_name:
                        details_rows.append(f"函数: {func_name}")
                    if variable:
                        details_rows.append(f"变量: {variable}")
                    if defect_type == 'HEAPOOB' and allocation_size:
                        details_rows.append(f"分配大小: {allocation_size}")
                    if defect_type == 'CONCROOB':
                        if index_value is not None:
                            details_rows.append(f"索引值: {index_value}")
                        if array_size:
                            details_rows.append(f"数组大小: {array_size}")
                    if defect_type == 'USERINPUT' and tainted_variable:
                        details_rows.append(f"污点变量: {tainted_variable}")
                    if defect_type == 'UAF':
                        if freed_variable:
                            details_rows.append(f"已释放变量: {freed_variable}")
                        if free_function:
                            details_rows.append(f"释放函数: {free_function}")

                    if details_rows or message:
                        html_content += """
                            <div class=\"issue-details\">"""
                        if details_rows:
                            html_content += """
                                <div class=\"issue-details-title\">缺陷详情</div>
                                <div class=\"issue-details-content\">""" + " | ".join(details_rows) + """</div>"""
                        if message:
                            html_content += """
                                <div class=\"issue-details-title\">详细信息</div>
                                <div class=\"issue-details-content\">""" + message + """</div>"""
                        html_content += """
                            </div>"""
                    
                    # 添加源码上下文
                    if file_content and line > 0:
                        context_lines = self._get_code_context(file_content, line)
                        if context_lines:
                            html_content += f"""
                            <div class="code-context-section">
                                <div class="code-context-header">
                                    <span class="code-context-title">📍 源码上下文</span>
                                    <span class="code-context-line-tag">第 {line} 行</span>
                                </div>
                                <div class="code-context-container">"""
                            
                            for ctx_line in context_lines:
                                line_class = 'error-line' if ctx_line['is_error_line'] else ''
                                # HTML转义内容以防止XSS
                                import html as html_module
                                escaped_content = html_module.escape(ctx_line['content'])
                                html_content += f"""
                                    <div class="context-line {line_class}">
                                        <span class="context-line-number">{ctx_line['number']}</span>
                                        <span class="context-line-content">{escaped_content}</span>
                                    </div>"""
                            
                            html_content += """
                                </div>
                            </div>"""
                    
                    html_content += "</div>"
                
                html_content += """
                    </div>
                </div>"""
        
        html_content += """
            </div>
        </div>
    </div>
    
    <script>
        // 添加打印功能
        document.addEventListener('DOMContentLoaded', function() {
            // 可以在这里添加交互功能
            console.log('代码缺陷分析报告已加载');
        });
    </script>
</body>
</html>"""
        
        # 输出HTML
        output = io.BytesIO()
        output.write(html_content.encode('utf-8'))
        output.seek(0)
        return output
    
    def _generate_json(self, data: Dict[str, Any], options: Dict[str, Any]) -> io.BytesIO:
        """生成JSON报告"""
        output = io.BytesIO()
        # 与前端展示同步：精简导出数据结构
        src_files = data.get('fileResults', [])
        exported_files = []
        for f in src_files:
            issues = []
            for i in f.get('issues', []) or []:
                issues.append({
                    "defectType": i.get('defectType'),
                    "code": i.get('code'),
                    "description": i.get('description'),
                    "line": i.get('line'),
                    "message": i.get('message'),
                    "function": i.get('function'),
                    "variable": i.get('variable'),
                    "allocationSize": i.get('allocationSize'),
                    "indexValue": i.get('indexValue'),
                    "arraySize": i.get('arraySize'),
                    "taintedVariable": i.get('taintedVariable'),
                    "freedVariable": i.get('freedVariable'),
                    "freeFunction": i.get('freeFunction')
                })
            exported_files.append({
                "filePath": f.get('filePath'),
                "fileName": f.get('fileName'),
                "issues": issues
            })

        json_data = {
            "reportInfo": {
                "projectName": data.get('projectName', '未命名项目'),
                "generateTime": self.current_time.isoformat(),
                "generator": "CodeAnalysis Report Generator v1.0"
            },
            "summary": {
                "totalFiles": data.get('summary', {}).get('totalFiles', 0),
                "totalIssues": data.get('summary', {}).get('totalIssues', 0),
                "analysisTime": data.get('summary', {}).get('analysisTime'),
                "defectSummary": data.get('summary', {}).get('defectSummary', {})
            },
            "fileResults": exported_files,
            "metadata": {
                "exportFormat": "json",
                "dataVersion": "1.0"
            }
        }
        
        json_str = json.dumps(json_data, ensure_ascii=False, indent=2)
        output.write(json_str.encode('utf-8'))
        output.seek(0)
        return output

# 导出格式映射（支持HTML、JSON）
def get_export_formats():
    """获取可用的导出格式"""
    formats = {
        'html': {
            'name': 'HTML网页', 
            'extension': '.html', 
            'mime_type': 'text/html',
            'available': HTML_AVAILABLE,
            'dependency': None,
            'description': '和缺陷分析页面完全一样！可直接打印为PDF'
        },
        'json': {
            'name': 'JSON数据', 
            'extension': '.json', 
            'mime_type': 'application/json',
            'available': True,
            'dependency': None,
            'description': '原始分析数据，便于程序处理'
        }
    }
    
    # 添加依赖信息
    dependencies = {}
    
    return {
        'formats': formats,
        'dependencies': dependencies
    }

# 保持向后兼容性
EXPORT_FORMATS = get_export_formats() 