#!/usr/bin/env python3
"""
Manus 智能体任务执行系统 - 演示程序
展示系统的基本功能和能力
"""

import asyncio
import sys
import time
from loguru import logger
from src.system import ManusSystem


async def run_demo():
    """运行系统演示"""
    print("🚀 Manus 智能体任务执行系统 - 功能演示")
    print("=" * 60)
    
    try:
        # 初始化系统
        print("📋 步骤 1: 初始化系统...")
        system = ManusSystem()
        system_info = system.get_system_info()
        print(f"✅ 系统初始化完成！")
        print(f"📊 {system_info['system_name']} v{system_info['version']}")
        print(f"🛠️  可用工具: {system_info['total_tools']} 个")
        print(f"🤖 工作智能体: {system_info['total_workers']} 个")
        
        # 显示可用工具
        print(f"\n🔧 可用工具列表:")
        tool_names = system.tool_registry.get_available_tools()
        for i, name in enumerate(tool_names, 1):
            tool = system.tool_registry.get_tool(name)
            if tool:
                print(f"  {i:2d}. {name}: {tool.description}")
        
        # 演示任务
        print(f"\n📝 步骤 2: 执行演示任务...")
        demo_tasks = [
            {
                "title": "AI问答演示",
                "description": "你是什么模型？",
                "type": "AI问答",
                "expected": "直接调用AI模型回答"
            },
            {
                "title": "搜索任务演示",
                "description": "搜索关于Python异步编程的信息",
                "type": "网络搜索",
                "expected": "使用WebSearch工具执行"
            },
            {
                "title": "文件操作演示",
                "description": "检查当前项目的文件结构",
                "type": "文件操作",
                "expected": "使用FileOperation工具执行"
            }
        ]
        
        task_ids = []
        for i, task_info in enumerate(demo_tasks, 1):
            print(f"\n🔍 演示任务 {i}: {task_info['title']}")
            print(f"   类型: {task_info['type']}")
            print(f"   描述: {task_info['description']}")
            print(f"   预期: {task_info['expected']}")
            
            try:
                task_id = await system.submit_task(
                    title=task_info['title'],
                    description=task_info['description'],
                    created_by="demo_user"
                )
                task_ids.append(task_id)
                print(f"   ✅ 任务已提交，ID: {task_id}")
            except Exception as e:
                print(f"   ❌ 任务提交失败: {str(e)}")
        
        # 等待任务完成
        print(f"\n⏳ 步骤 3: 等待任务执行完成...")
        max_wait = 60  # 最大等待60秒
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            all_completed = True
            for task_id in task_ids:
                status = system.get_task_status(task_id)
                if status not in ['completed', 'failed']:
                    all_completed = False
                    break
            
            if all_completed:
                break
            
            print("   🔄 任务执行中...")
            await asyncio.sleep(3)
        
        # 显示结果
        print(f"\n📊 步骤 4: 任务执行结果...")
        print("-" * 40)
        
        for i, task_id in enumerate(task_ids):
            try:
                result = await system.get_task_result(task_id)
                status = system.get_task_status(task_id)
                
                print(f"\n📋 任务 {i+1}: {demo_tasks[i]['title']}")
                print(f"   状态: {status}")
                print(f"   任务ID: {task_id}")
                
                if result and result.get('final_result'):
                    final_result = result['final_result']
                    if isinstance(final_result, dict):
                        print(f"   结果: {final_result.get('summary', 'N/A')}")
                    else:
                        print(f"   结果: {final_result}")
                else:
                    print(f"   结果: 无结果数据")
                    
            except Exception as e:
                print(f"   ❌ 获取结果失败: {str(e)}")
        
        # 显示系统统计
        print(f"\n📈 步骤 5: 系统统计信息...")
        print("-" * 40)
        try:
            final_info = system.get_system_info()
            print(f"总任务数: {final_info['total_tasks']}")
            print(f"已完成任务: {final_info['completed_tasks']}")
            print(f"失败任务: {final_info['failed_tasks']}")
            print(f"活跃任务: {final_info['active_tasks']}")
        except Exception as e:
            print(f"无法获取系统统计: {str(e)}")
        
        print(f"\n🎉 演示完成！")
        print(f"系统已成功展示了AI问答、工具执行和任务管理能力。")
        print(f"现在你可以使用 'python run.py' 来执行自己的任务。")
        
    except Exception as e:
        print(f"❌ 演示运行失败: {str(e)}")
        logger.error(f"演示运行失败: {str(e)}")


def main():
    """主函数"""
    # 配置日志
    logger.remove()
    logger.add(sys.stderr, level="INFO", 
               format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>")
    
    # 运行演示
    asyncio.run(run_demo())


if __name__ == "__main__":
    main()
