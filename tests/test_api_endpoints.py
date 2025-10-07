#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络检测应用API端点集成测试
Integration tests for Network Detection App API endpoints
"""

import unittest
import json
import time
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 直接导入app.py中的create_app函数
import importlib.util
spec = importlib.util.spec_from_file_location("app", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py"))
app_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_module)
create_app = app_module.create_app


class TestAPIEndpoints(unittest.TestCase):
    """API端点集成测试"""
    
    def setUp(self):
        """测试前准备"""
        # 设置正确的工作目录
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        os.chdir(project_root)
        
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
    
    def tearDown(self):
        """测试后清理"""
        self.ctx.pop()
    
    def test_home_page(self):
        """测试主页面"""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('网络检测工具', response.get_data(as_text=True))
    
    def test_api_detect_get_info(self):
        """测试获取检测API信息"""
        response = self.client.get('/api/detect')
        self.assertEqual(response.status_code, 200)
        
        data = json.loads(response.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertIn('message', data)
        self.assertIn('endpoints', data)
        self.assertIn('statistics', data)
        self.assertIn('active_tasks', data['statistics'])
        self.assertIn('timestamp', data)
    
    def test_api_detect_start_detection(self):
        """测试启动检测任务"""
        response = self.client.post('/api/detect')
        self.assertEqual(response.status_code, 202)
        
        data = json.loads(response.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertIn('task_id', data)
        self.assertIn('message', data)
        
        return data['task_id']
    
    def test_api_status_nonexistent_task(self):
        """测试获取不存在任务的状态"""
        fake_task_id = 'nonexistent-task-id'
        response = self.client.get(f'/api/status/{fake_task_id}')
        self.assertEqual(response.status_code, 404)
        
        data = json.loads(response.get_data(as_text=True))
        self.assertFalse(data['success'])
        self.assertIn('error', data)
    
    def test_api_status_existing_task(self):
        """测试获取存在任务的状态"""
        # 先启动一个检测任务
        task_id = self.test_api_detect_start_detection()
        
        # 获取任务状态
        response = self.client.get(f'/api/status/{task_id}')
        self.assertEqual(response.status_code, 200)
        
        data = json.loads(response.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertIn('task', data)
        
        task = data['task']
        self.assertEqual(task['id'], task_id)
        self.assertIn('status', task)
        self.assertIn('progress', task)
        self.assertIn('message', task)
        self.assertIn('created_at', task)
    
    def test_complete_detection_workflow(self):
        """测试完整的检测工作流程"""
        # 启动检测
        response = self.client.post('/api/detect')
        self.assertEqual(response.status_code, 202)
        
        data = json.loads(response.get_data(as_text=True))
        task_id = data['task_id']
        
        # 轮询任务状态直到完成
        max_attempts = 30  # 最多等待30秒
        attempts = 0
        
        while attempts < max_attempts:
            response = self.client.get(f'/api/status/{task_id}')
            self.assertEqual(response.status_code, 200)
            
            data = json.loads(response.get_data(as_text=True))
            task = data['task']
            
            if task['status'] == 'completed':
                # 验证完成的任务结果
                self.assertIsNotNone(task['result'])
                self.assertIn('timestamp', task['result'])
                self.assertIn('connectivity', task['result'])
                self.assertIn('network_info', task['result'])
                self.assertIn('public_network', task['result'])
                self.assertIn('performance', task['result'])
                break
            elif task['status'] == 'failed':
                self.fail(f"检测任务失败: {task.get('error', '未知错误')}")
            
            attempts += 1
            time.sleep(1)
        
        if attempts >= max_attempts:
            self.fail("检测任务超时未完成")
    
    def test_error_handling_404(self):
        """测试404错误处理"""
        response = self.client.get('/nonexistent-page')
        self.assertEqual(response.status_code, 404)
        # 应该返回主页内容（根据错误处理逻辑）
        self.assertIn('网络检测工具', response.get_data(as_text=True))
    
    def test_api_error_handling_404(self):
        """测试API 404错误处理"""
        response = self.client.get('/api/nonexistent')
        self.assertEqual(response.status_code, 404)
        
        data = json.loads(response.get_data(as_text=True))
        self.assertFalse(data['success'])
        self.assertIn('error', data)
        self.assertIn('message', data)
        self.assertIn('timestamp', data)
        self.assertEqual(data['error'], '资源不存在')
    
    def test_api_error_handling_405(self):
        """测试API 405错误处理 - 方法不允许"""
        response = self.client.put('/api/detect')  # PUT方法不被允许
        self.assertEqual(response.status_code, 405)
        
        data = json.loads(response.get_data(as_text=True))
        self.assertFalse(data['success'])
        self.assertIn('error', data)
        self.assertIn('message', data)
        self.assertIn('timestamp', data)
        self.assertEqual(data['error'], '方法不允许')
    
    def test_api_status_invalid_task_id(self):
        """测试无效任务ID的错误处理"""
        response = self.client.get('/api/status/invalid')
        self.assertEqual(response.status_code, 400)
        
        data = json.loads(response.get_data(as_text=True))
        self.assertFalse(data['success'])
        self.assertEqual(data['error'], '无效任务ID')
        self.assertIn('timestamp', data)


if __name__ == '__main__':
    unittest.main()