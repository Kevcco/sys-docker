#!/usr/bin/env python3
"""
环境设置脚本 - 自动安装项目依赖
支持报告导出功能的完整依赖安装
"""

import subprocess
import sys
import os

def run_command(command, description):
    """执行命令并显示进度"""
    print(f"🔄 {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, 
                              capture_output=True, text=True)
        print(f"✅ {description} - 成功")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} - 失败")
        print(f"错误信息: {e.stderr}")
        return False

def install_dependencies():
    """安装项目依赖"""
    print("🚀 开始安装代码分析工具依赖...")
    print("=" * 60)
    
    # 基础依赖
    basic_deps = [
        "fastapi==0.104.1",
        "uvicorn[standard]==0.24.0", 
        "python-multipart==0.0.6",
        "requests==2.31.0",
        "pydantic==2.5.0",
        "pydantic-settings==2.1.0",
        "python-dotenv==1.0.0",
        "aiofiles==23.2.0",
        "sqlalchemy==2.0.23",
        "bcrypt==4.1.2",
        "python-jose[cryptography]==3.3.0",
        "passlib[bcrypt]==1.7.4",
        "dnspython==2.4.2"
    ]
    
    # 报告导出依赖
    report_deps = [
        "python-pptx==0.6.21",
        "python-docx==1.1.0", 
        "openpyxl==3.1.2",
        "reportlab==4.0.7",
        "Jinja2==3.1.2"
    ]
    
    all_deps = basic_deps + report_deps
    
    print("📦 安装基础依赖...")
    success_count = 0
    
    for dep in basic_deps:
        if run_command(f"pip install {dep}", f"安装 {dep.split('==')[0]}"):
            success_count += 1
    
    print("\n📊 安装报告导出依赖...")
    for dep in report_deps:
        if run_command(f"pip install {dep}", f"安装 {dep.split('==')[0]}"):
            success_count += 1
    
    print("\n" + "=" * 60)
    print(f"📈 安装完成: {success_count}/{len(all_deps)} 个包安装成功")
    
    if success_count == len(all_deps):
        print("🎉 所有依赖安装成功！")
        print("\n🚀 现在可以启动后端服务:")
        print("   python run.py")
        return True
    else:
        print("⚠️  部分依赖安装失败，请检查网络连接或Python环境")
        return False

def check_python_version():
    """检查Python版本"""
    version = sys.version_info
    print(f"🐍 Python版本: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("❌ 需要Python 3.8或更高版本")
        return False
    else:
        print("✅ Python版本符合要求")
        return True

def main():
    """主函数"""
    print("🛠️  代码分析工具环境设置")
    print("=" * 60)
    
    # 检查Python版本
    if not check_python_version():
        sys.exit(1)
    
    # 升级pip
    print("\n🔧 升级pip...")
    run_command("python -m pip install --upgrade pip", "升级pip")
    
    # 安装依赖
    if install_dependencies():
        print("\n✨ 环境设置完成！现在可以启动服务了。")
    else:
        print("\n❌ 环境设置失败，请手动安装依赖。")
        sys.exit(1)

if __name__ == "__main__":
    main() 