from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="code-analysis-api",
    version="1.0.0",
    author="Code Analysis Team",
    author_email="contact@example.com",
    description="基于DeepSeek的代码框架规范性分析系统",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/code-analysis-api",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Framework :: FastAPI",
        "Topic :: Software Development :: Quality Assurance",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    python_requires=">=3.8",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-asyncio>=0.21",
            "black>=22.0",
            "flake8>=5.0",
            "isort>=5.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "code-analysis-api=main:app",
        ],
    },
    keywords="code analysis, framework validation, deepseek, fastapi, code quality",
    project_urls={
        "Bug Reports": "https://github.com/yourusername/code-analysis-api/issues",
        "Source": "https://github.com/yourusername/code-analysis-api",
        "Documentation": "https://github.com/yourusername/code-analysis-api#readme",
    },
) 