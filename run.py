#!/usr/bin/env python3
"""
Manus 智能体任务执行系统 - 统一任务执行器
支持单次任务执行和交互模式
"""

import asyncio
import sys
import argparse
import time
from pathlib import Path
from loguru import logger
import signal # Added for signal handling

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 加载环境变量（必须在导入系统模块之前）
from dotenv import load_dotenv
load_dotenv()

from src.system import ManusSystem


class TaskExecutor:
    """任务执行器"""
    
    def __init__(self):
        self.system = None
        
    async def initialize_system(self):
        """初始化系统"""
        print("🚀 正在初始化 Manus 智能体系统...")
        try:
            self.system = ManusSystem()
            system_info = self.system.get_system_info()
            print("✅ 系统初始化完成！")
            print(f"📊 {system_info['system_name']} v{system_info['version']}")
            print(f"🛠️  可用工具: {system_info['total_tools']} 个")
            print(f"🤖 工作智能体: {system_info['total_workers']} 个")
            return True
        except Exception as e:
            print(f"❌ 系统初始化失败: {str(e)}")
            return False
    
    def show_available_tools(self):
        """显示可用工具"""
        print("\n🔧 可用工具列表:")
        tool_names = self.system.tool_registry.get_available_tools()
        for i, name in enumerate(tool_names, 1):
            tool = self.system.tool_registry.get_tool(name)
            if tool:
                print(f"  {i:2d}. {name}: {tool.description}")
    
    def show_example_tasks(self):
        """显示示例任务"""
        print("\n💡 示例任务:")
        examples = [
            "你是什么模型？",
            "搜索关于Python异步编程的信息",
            "检查当前项目的文件结构",
            "分析项目代码的复杂度",
            "查找GitHub上的机器学习项目",
            "获取Figma设计文件信息",
            "查询当前天气情况"
        ]
        for i, example in enumerate(examples, 1):
            print(f"  {i}. {example}")
    
    async def execute_single_task(self, task_description):
        """执行单个任务"""
        print(f"\n🚀 开始执行任务: {task_description}")
        print("=" * 60)
        
        try:
            # 提交任务
            print("📋 步骤 1: 提交任务到系统...")
            task_id = await self.system.submit_task(
                title=f"用户任务: {task_description[:30]}...",
                description=task_description,
                created_by="single_task_user"
            )
            
            print(f"✅ 任务已提交，ID: {task_id}")
            print("⏳ 等待任务执行...")
            print("-" * 40)
            
            # 等待任务完成
            max_wait = 300  # 最大等待300秒（5分钟）
            start_time = time.time()
            step_count = 2
            
            while time.time() - start_time < max_wait:
                task_status = self.system.get_task_status(task_id)
                
                if task_status == 'completed':
                    print(f"✅ 步骤 {step_count}: 任务执行完成！")
                    break
                elif task_status == 'failed':
                    print(f"❌ 步骤 {step_count}: 任务执行失败！")
                    break
                elif task_status in ['pending', 'planning', 'executing', 'verifying']:
                    print(f"🔄 步骤 {step_count}: 任务状态: {task_status}")
                    if task_status == 'planning':
                        print("   📝 智能体正在规划任务...")
                    elif task_status == 'executing':
                        print("   🚀 智能体正在执行任务...")
                    elif task_status == 'verifying':
                        print("   🔍 智能体正在验证结果...")
                    step_count += 1
                    await asyncio.sleep(2)
                else:
                    print(f"❓ 步骤 {step_count}: 未知任务状态: {task_status}")
                    step_count += 1
                    await asyncio.sleep(2)
            else:
                print(f"⏰ 步骤 {step_count}: 任务执行超时")
            
            # 显示执行结果
            print("\n" + "=" * 60)
            print("📊 任务执行结果")
            print("=" * 60)
            
            final_status = self.system.get_task_status(task_id)
            print(f"🎯 任务描述: {task_description}")
            print(f"🆔 任务ID: {task_id}")
            print(f"📈 最终状态: {final_status}")
            print(f"⏱️  执行时间: {time.time() - start_time:.1f} 秒")
            
            if final_status == 'completed':
                print("🎉 任务成功完成！")
                
                # 获取任务结果详情
                print("\n🔍 获取任务结果详情...")
                try:
                    task_result = await self.system.get_task_result(task_id)
                    if task_result:
                        print("✅ 任务结果获取成功！")
                        print("\n📋 任务结果详情:")
                        print("-" * 40)
                        
                        # 显示任务基本信息
                        print("📝 任务信息:")
                        print(f"  标题: {task_result.get('title', 'N/A')}")
                        print(f"  描述: {task_result.get('description', 'N/A')}")
                        print(f"  状态: {task_result.get('status', 'N/A')}")
                        print(f"  创建时间: {task_result.get('created_at', 'N/A')}")
                        print(f"  完成时间: {task_result.get('completed_at', 'N/A')}")
                        
                        # 显示执行结果
                        print("\n📊 执行结果:")
                        final_result = task_result.get('final_result')
                        if final_result:
                            if isinstance(final_result, dict):
                                for key, value in final_result.items():
                                    if key == 'data' and isinstance(value, dict):
                                        print(f"  📋 执行数据:")
                                        for data_key, data_value in value.items():
                                            print(f"    {data_key}: {data_value}")
                                    else:
                                        print(f"  {key}: {value}")
                            else:
                                print(f"  {final_result}")
                        else:
                            print("  ⚠️  没有执行结果数据")
                    else:
                        print("⚠️  任务结果为空")
                except Exception as e:
                    print(f"❌ 获取任务结果失败: {str(e)}")
            else:
                print("⚠️  任务未完成或失败")
            
            return True, task_id
            
        except Exception as e:
            print(f"❌ 任务执行出错: {str(e)}")
            return False, None
    
    async def run_interactive_mode(self):
        """运行交互模式"""
        print("\n🎮 进入交互模式")
        print("输入 'quit' 或 'exit' 退出，输入 'help' 显示帮助")
        print("-" * 40)
        
        while True:
            try:
                # 获取用户输入
                user_input = input("\n🎯 请输入任务 (或命令): ").strip()
                
                if not user_input:
                    continue
                
                # 处理特殊命令
                if user_input.lower() in ['quit', 'exit', 'q']:
                    print("👋 退出交互模式")
                    break
                elif user_input.lower() == 'help':
                    self.show_help()
                    continue
                elif user_input.lower() == 'tools':
                    self.show_available_tools()
                    continue
                elif user_input.lower() == 'status':
                    self.show_system_status()
                    continue
                elif user_input.lower() == 'clear':
                    print("\n" * 50)  # 清屏
                    continue
                
                # 执行任务
                success, task_id = await self.execute_single_task(user_input)
                
                # 询问是否继续
                print("\n" + "-" * 40)
                
            except KeyboardInterrupt:
                print("\n\n👋 用户中断，退出交互模式")
                break
            except EOFError:
                print("\n\n👋 输入结束，退出交互模式")
                break
            except Exception as e:
                print(f"\n❌ 程序出错: {str(e)}")
                logger.error(f"交互模式出错: {str(e)}")
    
    def show_help(self):
        """显示帮助信息"""
        print("\n📚 帮助信息:")
        print("=" * 40)
        print("🎯 任务输入:")
        print("  直接输入任务描述，如：'搜索Python教程'")
        print("  系统会自动分析任务类型并选择合适的工具")
        print()
        print("🔧 可用命令:")
        print("  help    - 显示此帮助信息")
        print("  tools   - 显示所有可用工具")
        print("  status  - 显示系统状态")
        print("  clear   - 清屏")
        print("  quit    - 退出交互模式")
        print()
        print("💡 任务类型:")
        print("  🤖 AI问答 - 直接调用AI模型回答")
        print("  🔍 搜索任务 - 网络搜索、内容搜索")
        print("  📁 文件任务 - 文件操作、目录检查")
        print("  📊 分析任务 - 数据分析、代码分析")
        print("  🌐 网络任务 - API调用、数据获取")
    
    def show_system_status(self):
        """显示系统状态"""
        try:
            system_info = self.system.get_system_info()
            print("\n📊 系统状态:")
            print("=" * 40)
            print(f"系统名称: {system_info['system_name']}")
            print(f"系统版本: {system_info['version']}")
            print(f"总任务数: {system_info['total_tasks']}")
            print(f"已完成任务: {system_info['completed_tasks']}")
            print(f"失败任务: {system_info['failed_tasks']}")
            print(f"活跃任务: {system_info['active_tasks']}")
            print(f"工作智能体: {system_info['total_workers']}")
            print(f"可用工具: {system_info['total_tools']}")
        except Exception as e:
            print(f"❌ 获取系统状态失败: {str(e)}")
    
    async def cleanup(self):
        """清理系统资源"""
        if self.system:
            try:
                print("🧹 正在清理任务执行器资源...")
                await self.system.graceful_shutdown()
                print("✅ 任务执行器资源清理完成")
            except Exception as e:
                logger.error(f"任务执行器清理时出错: {e}")
                # 尝试强制清理
                try:
                    await self.system.cleanup()
                except Exception as cleanup_error:
                    logger.error(f"强制清理也失败: {cleanup_error}")


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Manus 智能体任务执行系统")
    parser.add_argument("--mode", choices=["single", "interactive"], 
                       default="single", help="运行模式: single(单次) 或 interactive(交互)")
    parser.add_argument("--task", type=str, help="要执行的任务描述(单次模式)")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], 
                       default="INFO", help="日志级别")
    
    args = parser.parse_args()
    
    # 配置日志
    logger.remove()
    logger.add(sys.stderr, level=args.log_level, 
               format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>")
    
    # 创建任务执行器
    executor = TaskExecutor()
    
    # 初始化系统
    if not await executor.initialize_system():
        print("❌ 系统初始化失败，程序退出")
        return
    
    # 显示可用工具
    executor.show_available_tools()
    
    try:
        if args.mode == "single":
            # 单次任务模式
            if args.task:
                # 命令行指定任务
                await executor.execute_single_task(args.task)
            else:
                # 交互输入任务
                print("\n" + "=" * 60)
                print("🎯 单次任务执行模式")
                print("=" * 60)
                executor.show_example_tasks()
                
                task_description = input("\n📝 请输入任务描述: ").strip()
                if task_description:
                    await executor.execute_single_task(task_description)
                else:
                    print("⚠️  任务描述不能为空")
        
        elif args.mode == "interactive":
            # 交互模式
            print("\n" + "=" * 60)
            print("🎮 交互式任务执行模式")
            print("=" * 60)
            executor.show_example_tasks()
            await executor.run_interactive_mode()
        
    except KeyboardInterrupt:
        print("\n\n👋 用户中断程序")
    except Exception as e:
        logger.error(f"程序运行出错: {str(e)}")
        raise
    
    return executor


if __name__ == "__main__":
    # 全局变量用于存储执行器实例
    global_executor = None
    
    def signal_handler(signum, frame):
        """信号处理器"""
        print(f"\n\n🛑 收到信号 {signum}，开始优雅关闭...")
        if global_executor and global_executor.system:
            try:
                # 创建清理任务
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(global_executor.cleanup())
                else:
                    asyncio.run(global_executor.cleanup())
            except Exception as e:
                print(f"⚠️ 信号处理时清理出错: {e}")
        sys.exit(0)
    
    # 注册信号处理器
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # 运行主程序
        global_executor = asyncio.run(main()) # Assign the executor to global_executor
        if global_executor:
            # 在程序正常退出时也进行清理
            asyncio.run(global_executor.cleanup())
    except KeyboardInterrupt:
        print("\n\n👋 用户中断程序")
        if global_executor:
            try:
                asyncio.run(global_executor.cleanup())
            except Exception as e:
                print(f"⚠️ 清理时出错: {e}")
    except Exception as e:
        logger.error(f"程序异常退出: {e}")
        if global_executor:
            try:
                asyncio.run(global_executor.cleanup())
            except Exception as cleanup_error:
                print(f"⚠️ 异常退出时清理出错: {cleanup_error}")
        sys.exit(1)
