from typing import List, Dict, Optional, Any, Callable, TYPE_CHECKING
import logging

if TYPE_CHECKING:
    from character import Character

logger = logging.getLogger(__name__)


class Task:
    def __init__(self, name: str, description: str, 
                 success_condition: Optional[Callable] = None,
                 failure_condition: Optional[Callable] = None):
        self.name = name
        self.description = description
        self.success_condition = success_condition  # Function that returns True when task succeeds
        self.failure_condition = failure_condition  # Function that returns True when task fails
        self.completed = False
        self.failed = False
        self.progress: Dict[str, Any] = {}  # Track progress on the task
    
    def check_success(self, context: Dict[str, Any] = None) -> bool:
        """Check if task success condition is met."""
        if self.completed:
            return True
        if self.success_condition:
            try:
                result = self.success_condition(context or {})
                if result:
                    self.completed = True
                return result
            except Exception as e:
                logger.error(f"Error checking success condition for task {self.name}: {e}")
        return False
    
    def check_failure(self, context: Dict[str, Any] = None) -> bool:
        """Check if task failure condition is met."""
        if self.failed:
            return True
        if self.failure_condition:
            try:
                result = self.failure_condition(context or {})
                if result:
                    self.failed = True
                return result
            except Exception as e:
                logger.error(f"Error checking failure condition for task {self.name}: {e}")
        return False
    
    def update_progress(self, key: str, value: Any):
        """Update progress on the task."""
        self.progress[key] = value
    
    def __repr__(self):
        status = "completed" if self.completed else ("failed" if self.failed else "in_progress")
        return f"Task(name='{self.name}', status='{status}')"


class Agenda:
    def __init__(self, name: str, description: str, hidden: bool = False):
        self.name = name
        self.description = description
        self.tasks: List[Task] = []
        self.tasks_progress: List[Dict[str, Any]] = []  # Historical progress tracking
        self.completion_event: Optional[str] = None  # Event name that triggers completion
        self.effects: List[Dict[str, Any]] = []  # Effects when agenda completes
        self.hidden = hidden
        self.completed = False
        self.owner: Optional['Character'] = None
    
    def add_task(self, task: Task):
        """Add a task to this agenda."""
        if task not in self.tasks:
            self.tasks.append(task)
    
    def remove_task(self, task: Task):
        """Remove a task from this agenda."""
        if task in self.tasks:
            self.tasks.remove(task)
    
    def check_completion(self, context: Dict[str, Any] = None) -> bool:
        """Check if all tasks are completed."""
        if self.completed:
            return True
        
        # Check if all tasks are completed
        all_completed = all(task.completed for task in self.tasks)
        if all_completed and self.tasks:
            self.completed = True
            return True
        
        # Check if completion event occurred
        if self.completion_event and context:
            event_name = context.get("event_name")
            if event_name == self.completion_event:
                self.completed = True
                return True
        
        return False
    
    def apply_effects(self, character: Optional['Character'] = None):
        """Apply agenda completion effects."""
        if not self.completed:
            return
        
        for effect in self.effects:
            effect_type = effect.get("type")
            if effect_type == "attribute_modifier" and character:
                attr = effect.get("attribute")
                value = effect.get("value", 0)
                if attr in character.attributes:
                    character.attributes[attr] = max(0, min(100,
                        character.attributes[attr] + value))
            elif effect_type == "relationship_modifier" and character:
                target = effect.get("target")
                value = effect.get("value", 0)
                if target in character.relationships:
                    character.relationships[target] = max(-1, min(1,
                        character.relationships[target] + value))
            # Add more effect types as needed
    
    def get_progress_summary(self) -> str:
        """Get a summary of agenda progress."""
        completed_count = sum(1 for task in self.tasks if task.completed)
        total_count = len(self.tasks)
        return f"{completed_count}/{total_count} tasks completed"
    
    def __repr__(self):
        status = "completed" if self.completed else "active"
        return f"Agenda(name='{self.name}', status='{status}', {self.get_progress_summary()})"
