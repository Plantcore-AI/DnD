import random
from typing import List, Dict, Optional, Any
from env import Event, Location
from character import Character
from utils import call_llm, extract_json_from_response
import json
import logging

logger = logging.getLogger(__name__)

logger = logging.getLogger(__name__)


def roll_dice(threshold: int) -> bool:
    """Roll a d100 and check if result >= threshold."""
    return random.randint(1, 100) >= threshold


def roll_dice_value(sides: int = 20) -> int:
    """Roll a dice with specified number of sides."""
    return random.randint(1, sides)


class EventSchedule:
    def __init__(self):
        self.weekly: List[Event] = []
        self.monthly: List[Event] = []
        self.random: List[Event] = []
        self.triggered: List[Event] = []  # Events triggered by conditions
    
    def add_weekly_event(self, event: Event):
        """Add an event that occurs weekly."""
        if event not in self.weekly:
            self.weekly.append(event)
    
    def add_monthly_event(self, event: Event):
        """Add an event that occurs monthly."""
        if event not in self.monthly:
            self.monthly.append(event)
    
    def add_random_event(self, event: Event, probability: float = 0.1):
        """Add a random event with a probability of occurring."""
        if event not in self.random:
            self.random.append((event, probability))
    
    def get_weekly_events(self) -> List[Event]:
        """Get all weekly events."""
        return self.weekly.copy()
    
    def get_monthly_events(self) -> List[Event]:
        """Get all monthly events."""
        return self.monthly.copy()
    
    def get_random_events(self) -> List[Event]:
        """Get random events that should occur this turn."""
        occurring = []
        for event, probability in self.random:
            if random.random() < probability:
                occurring.append(event)
        return occurring


class DM:
    def __init__(self, llm_model: str = "gpt-4", characters: Optional[List[Character]] = None,
                 locations: Optional[List[Location]] = None):
        self.llm_model = llm_model
        self.characters: List[Character] = characters or []
        self.locations: List[Location] = locations or []
        self.event_schedule = EventSchedule()
        self.active_events: List[Event] = []
        self.game_state: Dict[str, Any] = {
            "turn": 0,
            "week": 0,
            "month": 0,
        }
        self.narrative_style: str = "immersive"  # "immersive", "cinematic", "minimal"
    
    def add_character(self, character: Character):
        """Add a character to the game."""
        if character not in self.characters:
            self.characters.append(character)
    
    def add_location(self, location: Location):
        """Add a location to the game."""
        if location not in self.locations:
            self.locations.append(location)
    
    def generate_event(self, event_type: str = "regular", 
                      context: Optional[str] = None, max_steps: Optional[int] = None) -> Event:
        """Generate a new event using LLM."""
        # Build context about current game state
        game_context = f"""Game State:
Turn: {self.game_state['turn']}
Week: {self.game_state['week']}
Month: {self.game_state['month']}

Characters: {', '.join([c.name for c in self.characters])}
Locations: {', '.join([l.name for l in self.locations])}

Active Events: {len(self.active_events)}
"""

        system_prompt = f"""你是一个D&D风格游戏的游戏主持人（DM）。你正在为游戏生成实际的事件内容。

重要：
- 所有事件内容（名称、描述、背景）必须用中文
- 这是实际游戏进行中的事件，不是计划或建议
- 生成真实、具体的事件，让角色能够实际参与和互动"""

        user_prompt = f"""游戏状态：
{game_context}

{context if context else ''}

创建一个符合当前游戏状态的{event_type}类型事件。返回JSON对象，包含：
- name: 事件名称（中文）
- description: 事件简要描述（中文）
- type: 事件类型（regular, combat, social, exploration, crisis）
- suggested_participants: 应该参与的角色名称列表
- suggested_locations: 事件可能发生的地点名称列表
- context: 事件的详细背景/设置（中文）

格式：{{"name": "...", "description": "...", "type": "...", "suggested_participants": [...], "suggested_locations": [...], "context": "..."}}"""

        try:
            response = call_llm(user_prompt, model=self.llm_model, system_prompt=system_prompt)
            data = extract_json_from_response(response)
            
            event = Event(
                name=data.get("name", "Unnamed Event"),
                description=data.get("description", ""),
                event_type=data.get("type", event_type),
                max_steps=max_steps
            )
            event.context = data.get("context", "")
            
            # Add suggested participants
            for char_name in data.get("suggested_participants", []):
                char = next((c for c in self.characters if c.name == char_name), None)
                if char:
                    event.add_participant(char)
            
            # Add suggested locations
            for loc_name in data.get("suggested_locations", []):
                loc = next((l for l in self.locations if l.name == loc_name), None)
                if loc:
                    event.add_location(loc)
            
            return event
        except Exception as e:
            logger.error(f"Error generating event: {e}")
            # Fallback event
            return Event(
                name="随机事件",
                description="发生了意想不到的事情。",
                event_type=event_type,
                max_steps=max_steps
            )

    def provide_narration(self, event: Event, situation: str = "general") -> str:
        """Generate DM narration for the current situation."""
        game_context = f"""游戏状态:
回合: {self.game_state['turn']}
角色: {', '.join([c.name for c in self.characters])}
地点: {', '.join([l.name for l in self.locations])}
"""
        
        recent_dialogue = "\n".join([
            f"{d['speaker']}: {d['content']}" 
            for d in event.dialogue[-3:]
        ]) if event.dialogue else "对话刚刚开始"
        
        system_prompt = """你是一个D&D游戏的游戏主持人（DM）。你的职责是：
1. 描述场景和环境变化
2. 叙述角色的行动和反应
3. 添加戏剧性和氛围
4. 推动故事发展
5. 所有叙述必须用中文
6. 直接描述正在发生的事情，不要使用"你看到"、"你注意到"等，直接描述客观事实

这是实际游戏进行中，直接描述正在发生的事情。"""
        
        if situation == "opening":
            prompt = f"""{game_context}

事件: {event.name}
描述: {event.description}
背景: {event.context}
参与者: {', '.join([p.name for p in event.participants])}
地点: {', '.join([l.name for l in event.locations]) if event.locations else '未知'}

事件刚刚开始。描述场景设置和初始情况，让玩家了解正在发生什么。用2-3句话描述。"""
        elif situation == "mid_event":
            prompt = f"""{game_context}

事件: {event.name}
描述: {event.description}
背景: {event.context}
参与者: {', '.join([p.name for p in event.participants])}
地点: {', '.join([l.name for l in event.locations]) if event.locations else '未知'}

最近对话:
{recent_dialogue}

事件正在进行中。根据对话内容，描述环境、氛围或角色的非语言反应。用1-2句话。如果对话已经很丰富，可以省略。"""
        else:  # closing
            prompt = f"""{game_context}

事件: {event.name}
描述: {event.description}
背景: {event.context}
参与者: {', '.join([p.name for p in event.participants])}
地点: {', '.join([l.name for l in event.locations]) if event.locations else '未知'}

完整对话:
{chr(10).join([f"{d['speaker']}: {d['content']}" for d in event.dialogue])}

事件即将结束。描述事件的结局、结果或后续影响。用2-3句话。"""
        
        try:
            narration = call_llm(prompt, model=self.llm_model, system_prompt=system_prompt, max_tokens=200)
            return narration.strip()
        except Exception as e:
            logger.error(f"Error generating DM narration: {e}")
            return ""
    
    def decide_event_continuation(self, event: Event) -> Dict[str, Any]:
        """DM decides whether event should continue and how many rounds remain."""
        game_context = f"""游戏状态:
回合: {self.game_state['turn']}
当前步数: {event.current_step}/{event.max_steps}
"""
        
        recent_dialogue = "\n".join([
            f"{d['speaker']}: {d['content']}" 
            for d in event.dialogue[-5:]
        ]) if event.dialogue else "对话刚刚开始"
        
        system_prompt = """你是一个D&D游戏的游戏主持人（DM）。你需要评估事件的进展并决定：
1. 事件是否应该继续
2. 如果继续，还需要多少轮（一轮=所有参与者都发言一次）
3. 如果应该结束，为什么

考虑因素：
- 对话是否已经充分
- 事件目标是否达成
- 故事是否自然结束
- 是否需要更多互动

所有回应必须用中文。"""
        
        prompt = f"""{game_context}

事件信息:
名称: {event.name}
描述: {event.description}
类型: {event.type}
背景: {event.context}

参与者: {', '.join([p.name for p in event.participants])}
地点: {', '.join([l.name for l in event.locations]) if event.locations else '未知'}

当前对话:
{recent_dialogue}

评估事件进展并返回JSON:
{{
    "should_continue": boolean (事件是否应该继续),
    "remaining_rounds": integer (如果继续，还需要多少轮，0-10),
    "reason": "string (继续或结束的原因，中文)"
}}

如果should_continue为false，remaining_rounds应为0。"""
        
        try:
            response = call_llm(prompt, model=self.llm_model, system_prompt=system_prompt, max_tokens=300)
            decision = extract_json_from_response(response)
            
            should_continue = decision.get("should_continue", True)
            remaining_rounds = max(0, min(10, decision.get("remaining_rounds", 3)))
            reason = decision.get("reason", "")
            
            # Calculate remaining steps based on remaining rounds
            if event.participants:
                participants_per_round = len(event.participants)
                remaining_steps = remaining_rounds * participants_per_round
                # Update event max_steps to reflect DM's decision
                event.max_steps = event.current_step + remaining_steps
            else:
                remaining_steps = 0
                should_continue = False
            
            return {
                "should_continue": should_continue,
                "remaining_rounds": remaining_rounds,
                "remaining_steps": remaining_steps,
                "reason": reason
            }
        except Exception as e:
            logger.error(f"Error in DM event decision: {e}")
            # Fallback: continue with default calculation
            remaining_steps = event.get_remaining_steps()
            remaining_rounds = event.get_remaining_rounds()
            return {
                "should_continue": remaining_steps > 0,
                "remaining_rounds": remaining_rounds,
                "remaining_steps": remaining_steps,
                "reason": "使用默认计算"
            }
    
    def step_event(self, event: Event) -> Dict[str, Any]:
        """Advance an event one step, getting the next character's response."""
        if event.state != "active":
            event.state = "active"
            # Add opening narration when event starts
            if not event.dialogue:
                opening_narration = self.provide_narration(event, situation="opening")
                if opening_narration:
                    event.add_dialogue(None, opening_narration)  # DM narration has no speaker character
        
        # Increment step counter
        event.current_step += 1
        
        # DM decides on event continuation (every 2-3 steps or at key points)
        dm_decision = None
        if event.current_step % 3 == 0 or event.current_step == 1:
            dm_decision = self.decide_event_continuation(event)
            # Update event max_steps based on DM's decision
            if dm_decision["remaining_steps"] >= 0:
                event.max_steps = event.current_step + dm_decision["remaining_steps"]
        
        # Get next speaker
        speaker = event.get_current_speaker()
        if not speaker:
            # No more speakers, event might be complete
            if not event.participants:
                event.complete({"type": "natural_end", "reason": "No participants"})
                return {"status": "completed", "event": event}
            # Default to first participant
            speaker = event.participants[0]
            if not event.order_of_speech:
                event.set_speech_order([speaker])
        
        # Calculate remaining steps and rounds (use DM decision if available)
        if dm_decision:
            remaining_steps = dm_decision["remaining_steps"]
            remaining_rounds = dm_decision["remaining_rounds"]
        else:
            remaining_steps = event.get_remaining_steps()
            remaining_rounds = event.get_remaining_rounds()
        
        # Build context for character response
        event_context = f"""事件: {event.name}
描述: {event.description}
类型: {event.type}
背景: {event.context}

最近对话:
{chr(10).join([f"{d['speaker']}: {d['content']}" for d in event.dialogue[-3:]])}

其他参与者: {', '.join([p.name for p in event.participants if p != speaker])}
地点: {', '.join([l.name for l in event.locations]) if event.locations else '未知'}

重要提示: 此事件还剩 {remaining_steps} 步（{remaining_rounds} 轮）。
一轮是指所有参与者都发言一次。请据此规划你的行动 - 如果时间紧迫，你需要更果断；
如果还有很多轮，你可以慢慢来。
{f'DM评估: {dm_decision["reason"]}' if dm_decision and dm_decision.get("reason") else ''}
"""
        
        # Get visible agendas for this character
        visible_agendas = speaker.get_visible_agendas(self.characters)
        
        # Get character response
        messages = [
            {"role": d["speaker"], "content": d["content"]} 
            for d in event.dialogue[-5:]
        ]
        response = speaker.respond(messages, context=event_context, visible_agendas=visible_agendas)
        
        # Add to event dialogue
        event.add_dialogue(speaker, response)
        
        # Occasionally add DM narration (every 3-4 steps or when dialogue is getting long)
        if event.current_step % 3 == 0 and len(event.dialogue) > 2:
            mid_narration = self.provide_narration(event, situation="mid_event")
            if mid_narration:
                event.add_dialogue(None, mid_narration)  # DM narration
        
        # Check if event should complete (based on DM decision or step limit)
        if dm_decision and not dm_decision["should_continue"]:
            # DM decided event should end
            closing_narration = self.provide_narration(event, situation="closing")
            if closing_narration:
                event.add_dialogue(None, closing_narration)
            event.complete({
                "type": "dm_decision", 
                "reason": dm_decision.get("reason", "DM决定结束事件")
            })
            return {"status": "completed", "event": event, "response": response, "dm_decision": dm_decision}
        
        if event.current_step >= event.max_steps:
            # Reached step limit
            closing_narration = self.provide_narration(event, situation="closing")
            if closing_narration:
                event.add_dialogue(None, closing_narration)
            event.complete({"type": "step_limit", "reason": f"Reached maximum steps ({event.max_steps})"})
            return {"status": "completed", "event": event, "response": response}
        
        return {
            "status": "active", 
            "event": event, 
            "response": response, 
            "speaker": speaker.name,
            "remaining_steps": remaining_steps,
            "remaining_rounds": remaining_rounds,
            "dm_decision": dm_decision
        }

    def initiate_event(self, event: Event):
        """Decide the participants of the event, along with locations and the order of speech."""
        # If event already has participants, use them
        if not event.participants:
            # Select relevant participants based on location and relationships
            for location in event.locations:
                for char in location.characters:
                    if char not in event.participants:
                        event.add_participant(char)
        
        # If still no participants, add characters from nearby locations
        if not event.participants:
            for char in self.characters:
                if char.location and char.location in event.locations:
                    event.add_participant(char)
        
        # If no locations specified, use first character's location
        if not event.locations:
            for char in event.participants:
                if char.location:
                    event.add_location(char.location)
                    break
        
        # If still no participants, add at least one character
        if not event.participants and self.characters:
            # Add a random character
            import random
            char = random.choice(self.characters)
            event.add_participant(char)
            if char.location:
                event.add_location(char.location)
        
        # If still no locations, use first available location
        if not event.locations and self.locations:
            event.add_location(self.locations[0])
            # Add characters from that location
            for char in self.locations[0].characters:
                if char not in event.participants:
                    event.add_participant(char)
        
        # Set speech order (random or based on relationships)
        if not event.order_of_speech and event.participants:
            # Simple: random order
            event.set_speech_order(list(event.participants))
        
        event.state = "active"
        if event not in self.active_events:
            self.active_events.append(event)
        
        logger.info(f"Initiated event: {event.name} with {len(event.participants)} participants")

    def update_character(self, character: Character, event: Optional[Event] = None) -> Dict[str, Any]:
        """Go through all the persons involved and update their attributes, check for singularities, etc. and update their agenda.
        
        Returns a dictionary with attribute changes and other updates.
        """
        old_attributes = character.attributes.copy()
        old_relationships = character.relationships.copy()
        
        # Check for singularities
        if character.singularity():
            logger.warning(f"Character {character.name} has reached singularity state!")
            # Could trigger special events here
        
        # Apply event-based attribute changes
        if event:
            attribute_changes = self._calculate_event_attribute_changes(character, event)
            if attribute_changes:
                character.update_attributes(attribute_changes)
        
        # Update agenda progress
        for agenda in character.agenda:
            context = {
                "character": character.name,
                "attributes": character.attributes,
                "relationships": character.relationships,
                "event_name": event.name if event else None
            }
            agenda.check_completion(context)
            if agenda.completed:
                agenda.apply_effects(character)
        
        # Update character from recent history (LLM-based analysis)
        if character.history:
            character.initialize_from_history(character.history[-20:])  # Last 20 interactions
        
        # Calculate changes
        attribute_changes = {
            key: character.attributes[key] - old_attributes.get(key, 0)
            for key in character.attributes.keys()
            if character.attributes[key] != old_attributes.get(key, 0)
        }
        
        relationship_changes = {
            key: character.relationships[key] - old_relationships.get(key, 0.0)
            for key in character.relationships.keys()
            if abs(character.relationships[key] - old_relationships.get(key, 0.0)) > 0.01
        }
        
        return {
            "character": character.name,
            "attribute_changes": attribute_changes,
            "relationship_changes": relationship_changes,
            "attributes": character.attributes.copy()
        }
    
    def _calculate_event_attribute_changes(self, character: Character, event: Event) -> Dict[str, int]:
        """Calculate automatic attribute changes based on event participation."""
        changes = {}
        
        # Base participation bonus (small positive change)
        if character in event.participants:
            # Social events increase charm
            if event.type == "social":
                changes["charm"] = 1
                changes["energy"] = -1  # Socializing is tiring
            
            # Combat events increase energy and decrease sanity
            elif event.type == "combat":
                changes["energy"] = -2
                changes["sanity"] = -1
            
            # Exploration events increase theory and tech
            elif event.type == "exploration":
                changes["theory"] = 1
                changes["tech"] = 1
                changes["energy"] = -1
            
            # Crisis events decrease sanity and energy
            elif event.type == "crisis":
                changes["sanity"] = -2
                changes["energy"] = -2
                changes["theory"] = 1  # Learning from crisis
            
            # Regular events have minimal impact
            else:
                changes["energy"] = -1
        
        # Bonus for active participation (spoke multiple times)
        dialogue_count = sum(1 for d in event.dialogue if d.get("speaker") == character.name)
        if dialogue_count >= 3:
            changes["charm"] = changes.get("charm", 0) + 1
        
        return changes

    def process_turn(self) -> List[Dict[str, Any]]:
        """Process one game turn, returning all events and updates."""
        self.game_state["turn"] += 1
        
        # Check for scheduled events
        if self.game_state["turn"] % 7 == 0:
            self.game_state["week"] += 1
            for event in self.event_schedule.get_weekly_events():
                self.initiate_event(event)
        
        if self.game_state["turn"] % 30 == 0:
            self.game_state["month"] += 1
            for event in self.event_schedule.get_monthly_events():
                self.initiate_event(event)
        
        # Check for random events
        for event in self.event_schedule.get_random_events():
            self.initiate_event(event)
        
        # Process active events
        results = []
        events_to_remove = []
        
        for event in self.active_events:
            if event.is_complete():
                events_to_remove.append(event)
                continue
            
            result = self.step_event(event)
            results.append(result)
            
            if result["status"] == "completed":
                events_to_remove.append(event)
        
        # Remove completed events
        for event in events_to_remove:
            if event in self.active_events:
                self.active_events.remove(event)
        
        # Update all characters (without event context for scheduled updates)
        for character in self.characters:
            self.update_character(character, event=None)
        
        return results