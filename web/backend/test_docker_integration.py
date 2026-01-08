#!/usr/bin/env python3
"""
Docker API集成测试脚本
用于验证Docker漏洞检测服务是否正常工作
"""

import requests
import json
import time
from typing import Dict, Any

def safe_print(*args, **kwargs):
    """避免 Windows 控制台编码问题的安全打印。"""
    text = " ".join(str(a) for a in args)
    try:
        print(text, **kwargs)
    except UnicodeEncodeError:
        # 回退到忽略无法编码的字符
        print(text.encode('utf-8', errors='ignore').decode('utf-8', errors='ignore'), **kwargs)

def test_docker_api_health():
    """测试Docker API健康状态"""
    safe_print("[INFO] 测试Docker API健康状态...")
    
    try:
        response = requests.get("http://localhost:5000/health", timeout=5)
        if response.status_code == 200:
            safe_print("[OK] Docker API健康检查通过")
            print(f"   响应: {response.json()}")
            return True
        else:
            safe_print(f"[ERR] Docker API健康检查失败: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        safe_print("[ERR] 无法连接到Docker API，请确保Docker容器正在运行")
        return False
    except Exception as e:
        safe_print(f"[ERR] Docker API健康检查异常: {str(e)}")
        return False

def test_docker_api_checkers():
    """测试获取可用检查器"""
    safe_print("\n[INFO] 测试获取可用检查器...")
    
    try:
        response = requests.get("http://localhost:5000/checkers", timeout=5)
        if response.status_code == 200:
            data = response.json()
            safe_print("[OK] 成功获取检查器列表")
            print(f"   可用检查器: {list(data.get('checkers', {}).keys())}")
            return True
        else:
            safe_print(f"[ERR] 获取检查器失败: {response.status_code}")
            return False
    except Exception as e:
        safe_print(f"[ERR] 获取检查器异常: {str(e)}")
        return False

def test_docker_api_analyze():
    """测试代码分析功能"""
    safe_print("\n[INFO] 测试代码分析功能...")
    
    # 测试用的C代码
    test_code = """
#include <stdio.h>
#include <stdlib.h>

int main() {
    int *x;  // 未初始化
    int arr[5];
    arr[10] = 100;  // 数组越界
    int *ptr = malloc(sizeof(int));
    free(ptr);
    *ptr = 200;  // Use-After-Free
    return 0;
}
"""
    
    payload = {
        "source_code": test_code,
        "config": {
            "function": "main",
            "checkers": ["uninit", "heapoob", "concroob", "userinput", "uaf"],
            "startLine": 1,
            "endLine": 20,
            "verbose": True,
            "language": "c"
        }
    }
    
    try:
        safe_print("   正在发送分析请求...")
        start_time = time.time()
        
        response = requests.post(
            "http://localhost:5000/analyze",
            json=payload,
            timeout=30
        )
        
        elapsed_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            safe_print(f"[OK] 代码分析成功 (用时: {elapsed_time:.2f}秒)")
            
            if data.get("success"):
                bugs = data.get("bugs", {})
                summary = data.get("summary", {})
                
                print(f"   总缺陷数: {summary.get('total_bugs', 0)}")
                for defect_type, count in summary.items():
                    if defect_type.endswith('_count'):
                        print(f"   {defect_type}: {count}")
                
                # 显示检测到的缺陷
                for defect_type, bug_list in bugs.items():
                    if bug_list:
                        print(f"   {defect_type}: {len(bug_list)} 个缺陷")
                        for i, bug in enumerate(bug_list[:2]):  # 只显示前2个
                            print(f"     - {bug.get('description', '未知缺陷')} (行 {bug.get('line', '?')})")
            else:
                safe_print(f"[ERR] 分析失败: {data.get('error', '未知错误')}")
                return False
                
            return True
        else:
            safe_print(f"[ERR] 代码分析失败: {response.status_code}")
            safe_print(f"   响应: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        safe_print("[ERR] 分析请求超时")
        return False
    except Exception as e:
        safe_print(f"[ERR] 代码分析异常: {str(e)}")
        return False

def test_backend_integration():
    """测试后端集成"""
    safe_print("\n[INFO] 测试后端集成...")
    
    try:
        from docker_client import DockerClient
        from models import CodeFile, AnalysisOptions, Language
        
        # 创建Docker客户端
        client = DockerClient()
        
        # 测试健康检查
        if not client.check_docker_api_health():
            safe_print("[ERR] Docker客户端健康检查失败")
            return False
        
        safe_print("[OK] Docker客户端健康检查通过")
        
        # 创建测试文件
        test_file = CodeFile(
            fileName="test.c",
            filePath="test.c",
            content="""
#include <stdio.h>
#include <stdlib.h>

int main() {
    int *x;
    return *x;
}
""",
            language=Language.C
        )
        
        # 测试分析
        options = AnalysisOptions()
        result = client.analyze_code([test_file], options)
        
        if result and "test.c" in result:
            file_result = result["test.c"]
            issues = file_result.get("issues", [])
            safe_print(f"[OK] 后端集成测试成功，检测到 {len(issues)} 个问题")
            return True
        else:
            safe_print("[ERR] 后端集成测试失败")
            return False
            
    except ImportError as e:
        safe_print(f"[ERR] 导入模块失败: {str(e)}")
        return False
    except Exception as e:
        safe_print(f"[ERR] 后端集成测试异常: {str(e)}")
        return False

def main():
    """主测试函数"""
    safe_print("[START] 开始Docker API集成测试")
    safe_print("=" * 50)
    
    tests = [
        ("Docker API健康检查", test_docker_api_health),
        ("获取检查器列表", test_docker_api_checkers),
        ("代码分析功能", test_docker_api_analyze),
        ("后端集成测试", test_backend_integration)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        safe_print(f"\n[TEST] {test_name}")
        safe_print("-" * 30)
        
        try:
            if test_func():
                passed += 1
                safe_print(f"[OK] {test_name} 通过")
            else:
                safe_print(f"[ERR] {test_name} 失败")
        except Exception as e:
            safe_print(f"[ERR] {test_name} 异常: {str(e)}")
    
    safe_print("\n" + "=" * 50)
    safe_print(f"[SUMMARY] 测试结果: {passed}/{total} 通过")
    
    if passed == total:
        safe_print("ALL PASSED: Docker API集成正常")
        return True
    else:
        safe_print("WARNING: 部分测试失败，请检查Docker容器状态")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
