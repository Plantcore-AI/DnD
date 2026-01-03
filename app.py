"""
Streamlit UI for the D&D game with LLM players and DM.
"""
import streamlit as st
import os
import sys
from typing import Optional

# Add current directory to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

try:
    from game import Game
    from logger import setup_logging, get_logger
except ImportError:
    # Try relative import
    from .game import Game
    from .logger import setup_logging, get_logger

# Setup logging
setup_logging(level=20, log_file="game.log")
logger = get_logger(__name__)

# Page config
st.set_page_config(
    page_title="D&D Game with LLM Players",
    page_icon="🎲",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .character-card {
        padding: 1rem;
        border-radius: 0.5rem;
        border: 1px solid #ddd;
        margin: 0.5rem 0;
        background-color: #f9f9f9;
    }
    .event-box {
        padding: 1rem;
        border-radius: 0.5rem;
        border: 2px solid #4CAF50;
        margin: 1rem 0;
        background-color: #e8f5e9;
    }
    .dialogue {
        padding: 0.5rem;
        margin: 0.5rem 0;
        border-left: 3px solid #2196F3;
        background-color: #e3f2fd;
    }
    .chat-message {
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        border-radius: 0.5rem;
        display: flex;
        flex-direction: column;
    }
    .chat-message-user {
        background-color: #e3f2fd;
        border-left: 4px solid #2196F3;
        margin-left: 2rem;
    }
    .chat-message-other {
        background-color: #f5f5f5;
        border-left: 4px solid #757575;
        margin-right: 2rem;
    }
    .chat-speaker {
        font-weight: bold;
        font-size: 0.9rem;
        color: #1976D2;
        margin-bottom: 0.25rem;
    }
    .chat-content {
        color: #333;
        line-height: 1.5;
    }
    .event-separator {
        text-align: center;
        margin: 1.5rem 0;
        padding: 0.5rem;
        background-color: #fff3cd;
        border: 1px solid #ffc107;
        border-radius: 0.5rem;
        font-weight: bold;
        color: #856404;
    }
    .stButton>button {
        width: 100%;
    }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """Initialize session state variables."""
    if 'game' not in st.session_state:
        st.session_state.game = None
    if 'game_initialized' not in st.session_state:
        st.session_state.game_initialized = False
    if 'event_history' not in st.session_state:
        st.session_state.event_history = []
    if 'current_event' not in st.session_state:
        st.session_state.current_event = None
    if 'setup_text' not in st.session_state:
        st.session_state.setup_text = ""


def create_game(llm_model: str = "gpt-4") -> Game:
    """Create a new game instance."""
    return Game(llm_model=llm_model)


def render_sidebar():
    """Render the sidebar with game controls and status."""
    with st.sidebar:
        st.title("🎲 游戏控制")
        
        # Model selection
        llm_model = st.selectbox(
            "选择LLM模型",
            ["gpt-4.1-nano", "gpt-4-turbo", "gpt-3.5-turbo"],
            index=0,
            key="llm_model"
        )
        
        st.divider()
        
        # Game initialization
        st.subheader("初始化游戏")
        
        init_mode = st.radio(
            "初始化方式",
            ["从文本", "默认设置"],
            key="init_mode"
        )
        
        if init_mode == "从文本":
            setup_text = st.text_area(
                "输入游戏设置文本",
                height=200,
                key="setup_text_input",
                placeholder="输入角色、地点、事件等描述..."
            )
            
            if st.button("初始化游戏", type="primary", use_container_width=True):
                if not setup_text.strip():
                    st.error("请输入游戏设置文本")
                elif not os.getenv("OPENAI_API_KEY"):
                    st.error("请设置 OPENAI_API_KEY 环境变量")
                else:
                    try:
                        with st.spinner("正在初始化游戏..."):
                            game = create_game(llm_model=llm_model)
                            game.initialize_from_text(setup_text)
                            st.session_state.game = game
                            st.session_state.game_initialized = True
                            st.session_state.event_history = []
                            st.success("游戏初始化成功！")
                            st.rerun()
                    except Exception as e:
                        st.error(f"初始化失败: {e}")
                        logger.error(f"Game initialization error: {e}")
        else:
            if st.button("使用默认设置初始化", type="primary", use_container_width=True):
                if not os.getenv("OPENAI_API_KEY"):
                    st.error("请设置 OPENAI_API_KEY 环境变量")
                else:
                    try:
                        with st.spinner("正在初始化游戏..."):
                            game = create_game(llm_model=llm_model)
                            game.initialize_game()
                            st.session_state.game = game
                            st.session_state.game_initialized = True
                            st.session_state.event_history = []
                            st.success("游戏初始化成功！")
                            st.rerun()
                    except Exception as e:
                        st.error(f"初始化失败: {e}")
                        logger.error(f"Game initialization error: {e}")
        
        st.divider()
        
        # Game controls
        if st.session_state.game_initialized:
            st.subheader("游戏操作")
            
            if st.button("进行一轮", type="primary", use_container_width=True):
                if st.session_state.game:
                    try:
                        with st.spinner("正在处理事件..."):
                            results = st.session_state.game.run_turn(silent=True)
                            if results:
                                st.session_state.event_history.extend(results)
                            st.rerun()
                    except Exception as e:
                        st.error(f"处理失败: {e}")
                        logger.error(f"Turn processing error: {e}")
                        import traceback
                        st.exception(e)
            
            if st.button("查看状态", use_container_width=True):
                st.session_state.show_status = not st.session_state.get('show_status', False)
                st.rerun()
            
            if st.button("查看属性", use_container_width=True):
                st.session_state.show_attributes = not st.session_state.get('show_attributes', False)
                st.rerun()
            
            st.divider()
            
            # Game status
            st.subheader("游戏状态")
            if st.session_state.game:
                game = st.session_state.game
                st.metric("回合数", game.turn_count)
                st.metric("活跃事件", len(game.dm.active_events))
                st.metric("角色数", len(game.dm.characters))
                st.metric("地点数", len(game.dm.locations))
            
            st.divider()
            
            # Reset game
            if st.button("重置游戏", use_container_width=True):
                st.session_state.game = None
                st.session_state.game_initialized = False
                st.session_state.event_history = []
                st.session_state.current_event = None
                st.rerun()


def render_character_cards(game: Game):
    """Render character information cards."""
    st.subheader("角色信息")
    
    if not game.dm.characters:
        st.info("暂无角色")
        return
    
    num_cols = min(3, max(1, len(game.dm.characters)))
    cols = st.columns(num_cols)
    
    for idx, char in enumerate(game.dm.characters):
        with cols[idx % num_cols]:
            with st.container():
                st.markdown(f"### {char.name}")
                st.markdown(f"*{char.description}*")
                
                if char.location:
                    st.caption(f"📍 {char.location.name}")
                
                # Attributes (simplified)
                attrs_text = ", ".join([
                    f"{k}: {v}" for k, v in list(char.attributes.items())[:3]
                ])
                st.caption(f"属性: {attrs_text}")
                
                if char.get_goals():
                    st.caption(f"目标: {', '.join(char.get_goals()[:2])}")


def render_active_events(game: Game):
    """Render active events."""
    if game.dm.active_events:
        st.subheader("活跃事件")
        for event in game.dm.active_events:
            with st.container():
                st.markdown(f"""
                <div class="event-box">
                    <h4>{event.name}</h4>
                    <p>{event.description}</p>
                    <small>参与者: {', '.join([p.name for p in event.participants])} | 
                    地点: {', '.join([l.name for l in event.locations]) if event.locations else '未知'} |
                    剩余: {event.get_remaining_steps()} 步 ({event.get_remaining_rounds()} 轮)</small>
                </div>
                """, unsafe_allow_html=True)
    else:
        st.info("当前没有活跃事件。点击'进行一轮'生成新事件。")


def render_chat_message(speaker: str, content: str, step: Optional[int] = None, is_current: bool = False):
    """Render a single chat message in dialogue style."""
    step_info = f" <small>(步骤 {step})</small>" if step else ""
    
    # DM narration has different styling
    if speaker == "DM":
        st.markdown(f"""
        <div style="text-align: center; margin: 1rem 0; padding: 0.75rem; background-color: #fff3cd; border-left: 4px solid #ff9800; border-radius: 0.5rem; font-style: italic; color: #856404;">
            <strong>🎲 {speaker}</strong>{step_info}<br>
            {content}
        </div>
        """, unsafe_allow_html=True)
    else:
        message_class = "chat-message-user" if is_current else "chat-message-other"
        st.markdown(f"""
        <div class="chat-message {message_class}">
            <div class="chat-speaker">{speaker}{step_info}</div>
            <div class="chat-content">{content}</div>
        </div>
        """, unsafe_allow_html=True)


def render_event_dialogue(event, dialogue_exchanges=None, show_all: bool = False):
    """Render dialogue from an event in chat style."""
    dialogues_to_show = []
    
    # Use dialogue_exchanges if provided (from recent turn), otherwise use event.dialogue
    if dialogue_exchanges:
        dialogues_to_show = dialogue_exchanges
    elif event.dialogue:
        if show_all:
            dialogues_to_show = [
                {
                    "speaker": d.get("speaker", "Unknown"),
                    "content": d.get("content", ""),
                    "step": idx + 1
                }
                for idx, d in enumerate(event.dialogue)
            ]
        else:
            dialogues_to_show = [
                {
                    "speaker": d.get("speaker", "Unknown"),
                    "content": d.get("content", ""),
                    "step": len(event.dialogue) - event.dialogue.index(d) if d in event.dialogue else 0
                }
                for d in event.dialogue[-10:]
            ]
    
    if dialogues_to_show:
        for dialogue in dialogues_to_show:
            speaker = dialogue.get("speaker", "Unknown")
            content = dialogue.get("content", "")
            step = dialogue.get("step")
            render_chat_message(speaker, content, step, is_current=True)


def render_main_content():
    """Render the main content area."""
    if not st.session_state.game_initialized:
        st.title("🎲 D&D游戏 - LLM玩家和DM")
        st.markdown("""
        ### 欢迎！
        
        这是一个使用大语言模型（LLM）作为玩家和游戏主持人的D&D风格游戏。
        
        **使用说明：**
        1. 在左侧边栏选择初始化方式
        2. 输入游戏设置文本或使用默认设置
        3. 点击"初始化游戏"
        4. 开始游戏！
        
        **注意：** 需要设置 `OPENAI_API_KEY` 环境变量。
        """)
        
        # Show example setup
        with st.expander("查看示例设置"):
            try:
                with open("example_setup.txt", "r", encoding="utf-8") as f:
                    example_text = f.read()
                st.text_area("示例设置文本", example_text, height=300)
            except:
                st.info("无法加载示例文件")
    else:
        game = st.session_state.game
        
        if not game:
            st.error("游戏未初始化")
            return
        
        # Title and turn info
        col1, col2 = st.columns([3, 1])
        with col1:
            st.title("🎲 D&D游戏进行中")
        with col2:
            st.metric("回合", game.turn_count)
        
        # Character cards
        render_character_cards(game)
        
        st.divider()
        
        # Active events
        render_active_events(game)
        
        # Show status if requested
        if st.session_state.get('show_status', False):
            st.divider()
            st.subheader("详细状态")
            with st.expander("查看完整状态"):
                status_text = f"""
                回合: {game.turn_count}
                活跃事件: {len(game.dm.active_events)}
                角色数: {len(game.dm.characters)}
                地点数: {len(game.dm.locations)}
                """
                st.text(status_text)
        
        # Show attributes if requested
        if st.session_state.get('show_attributes', False):
            st.divider()
            st.subheader("角色属性详情")
            for char in game.dm.characters:
                with st.expander(f"{char.name} 的属性"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.json(char.attributes)
                    with col2:
                        if char.relationships:
                            st.json(char.relationships)
        
        # Combined chat history - show all dialogue from current and past events
        st.divider()
        st.subheader("对话历史")
        
        # Collect all dialogue from history and current event
        all_dialogues = []
        
        # Add dialogues from event history
        if st.session_state.event_history:
            for result in st.session_state.event_history:
                if isinstance(result, dict):
                    event = result.get("event")
                    dialogue_exchanges = result.get("dialogue_exchanges", [])
                    
                    if event and dialogue_exchanges:
                        # Add event separator
                        all_dialogues.append({
                            "type": "event_separator",
                            "event_name": event.name,
                            "event_desc": event.description,
                            "steps": result.get("steps", 0)
                        })
                        
                        # Add dialogues
                        for exchange in dialogue_exchanges:
                            all_dialogues.append({
                                "type": "dialogue",
                                "speaker": exchange.get("speaker", "Unknown"),
                                "content": exchange.get("content", ""),
                                "step": exchange.get("step")
                            })
                        
                        # Add character updates if available
                        char_updates = result.get("character_updates", [])
                        if char_updates:
                            for update in char_updates:
                                attr_changes = update.get("attribute_changes", {})
                                if attr_changes:
                                    changes_str = ", ".join([
                                        f"{attr}: {change:+d}" for attr, change in attr_changes.items()
                                    ])
                                    all_dialogues.append({
                                        "type": "update",
                                        "character": update.get("character", "Unknown"),
                                        "changes": changes_str
                                    })
        
        # Add current event dialogue if available
        if game.dm.active_events:
            current_event = game.dm.active_events[0]
            
            # Check if we already added this event's dialogue
            current_event_in_history = False
            if st.session_state.event_history:
                latest_result = st.session_state.event_history[-1]
                if isinstance(latest_result, dict) and latest_result.get("event") == current_event:
                    current_event_in_history = True
            
            if not current_event_in_history and current_event.dialogue:
                # Add current event separator
                all_dialogues.append({
                    "type": "event_separator",
                    "event_name": current_event.name,
                    "event_desc": current_event.description,
                    "is_current": True
                })
                
                # Add current event dialogues (including DM narration)
                for idx, dialogue in enumerate(current_event.dialogue):
                    all_dialogues.append({
                        "type": "dialogue",
                        "speaker": dialogue.get("speaker", "Unknown"),
                        "content": dialogue.get("content", ""),
                        "step": idx + 1
                    })
        
        # Render all dialogues in chat style
        if all_dialogues:
            # Create a scrollable container
            with st.container():
                for item in all_dialogues:
                    if item["type"] == "event_separator":
                        is_current = item.get("is_current", False)
                        current_marker = " 🔴 进行中" if is_current else ""
                        steps_info = f" ({item.get('steps', 0)} 步)" if item.get('steps') else ""
                        st.markdown(f"""
                        <div class="event-separator">
                            📋 {item['event_name']}{current_marker}{steps_info}
                            <br><small>{item['event_desc']}</small>
                        </div>
                        """, unsafe_allow_html=True)
                    elif item["type"] == "dialogue":
                        render_chat_message(
                            item["speaker"],
                            item["content"],
                            item.get("step"),
                            is_current=False
                        )
                    elif item["type"] == "update":
                        st.info(f"💫 **{item['character']}** 属性更新: {item['changes']}")
        else:
            st.info("暂无对话历史。点击'进行一轮'开始游戏。")
        
        # Current event info box
        if game.dm.active_events:
            current_event = game.dm.active_events[0]
            with st.expander("📌 当前事件详情", expanded=False):
                st.markdown(f"**{current_event.name}**")
                st.markdown(f"{current_event.description}")
                if current_event.context:
                    st.markdown(f"*背景: {current_event.context}*")
                st.markdown(f"""
                - **参与者**: {', '.join([p.name for p in current_event.participants])}
                - **地点**: {', '.join([l.name for l in current_event.locations]) if current_event.locations else '未知'}
                - **剩余步数**: {current_event.get_remaining_steps()} 步 ({current_event.get_remaining_rounds()} 轮)
                - **事件类型**: {current_event.type}
                """)


def main():
    """Main Streamlit app."""
    init_session_state()
    render_sidebar()
    render_main_content()


if __name__ == "__main__":
    main()

