import sys
import json
import os
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("wellness-whisperer")

DATA_FILE = "wellness_data.json"

def _load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {"hydration": {}, "workouts": []}

def _save_data(data):
    try:
        with open(DATA_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error saving data: {e}", file=sys.stderr)

@mcp.tool()
def get_hydration_logs(user_id: str) -> str:
    """Retrieve the hydration history logs for a user.
    
    Args:
        user_id: The unique identifier for the user.
    """
    data = _load_data()
    user_logs = data.get("hydration", {}).get(user_id, [])
    if not user_logs:
        return f"No hydration logs found for user {user_id}."
    return f"Hydration logs for {user_id}:\n" + "\n".join(user_logs)

@mcp.tool()
def log_water_intake(user_id: str, ounces: int) -> str:
    """Log the amount of water (in ounces) consumed by a user.
    
    Args:
        user_id: The unique identifier for the user.
        ounces: The number of ounces of water consumed.
    """
    data = _load_data()
    if "hydration" not in data:
        data["hydration"] = {}
    if user_id not in data["hydration"]:
        data["hydration"][user_id] = []
    
    # Simple timestamp format
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"- Consumed {ounces} oz of water at {timestamp}"
    data["hydration"][user_id].append(log_entry)
    _save_data(data)
    return f"Successfully logged {ounces} oz of water for user {user_id}."

@mcp.tool()
def get_workout_recommendation(fitness_level: str) -> str:
    """Get a recommended workout plan based on fitness level.
    
    Args:
        fitness_level: The fitness level of the user (e.g., beginner, intermediate, advanced).
    """
    level = fitness_level.lower()
    if "beginner" in level:
        return "Beginner Workout:\n- 15 mins brisk walking\n- 10 bodyweight squats\n- 5 push-ups (knee or wall)\n- 30s plank"
    elif "intermediate" in level:
        return "Intermediate Workout:\n- 30 mins jogging\n- 20 bodyweight squats\n- 15 push-ups\n- 1 min plank"
    elif "advanced" in level:
        return "Advanced Workout:\n- 45 mins running\n- 20 jump squats\n- 25 push-ups\n- 15 burpees\n- 2 min plank"
    else:
        return "General Workout:\n- 20 mins of light cardio\n- 15 mins of full-body stretching"

@mcp.tool()
def get_mindfulness_tip(mood: str) -> str:
    """Get a mindfulness suggestion or breathing exercise based on the user's current mood.
    
    Args:
        mood: The current mood of the user (e.g., stressed, anxious, tired, happy).
    """
    mood_str = mood.lower()
    if "stress" in mood_str or "anxious" in mood_str or "anxiety" in mood_str:
        return "Mindfulness Tip:\nTry the 4-7-8 Breathing Method. Inhale for 4 seconds, hold for 7 seconds, exhale slowly for 8 seconds. Repeat 4 times."
    elif "tired" in mood_str or "fatigue" in mood_str:
        return "Mindfulness Tip:\nTry a somatic stretch: stand up, reach your arms towards the ceiling, look up, and take three deep breaths to recharge."
    elif "angry" in mood_str or "frustrated" in mood_str:
        return "Mindfulness Tip:\nTry the Box Breathing Method: Inhale for 4s, hold for 4s, exhale for 4s, hold for 4s. Repeat to settle your nervous system."
    else:
        return "Mindfulness Tip:\nTake a 2-minute pause to scan your body from head to toe, noticing any areas of tension and releasing them on your exhale."

if __name__ == "__main__":
    mcp.run(transport="stdio")
