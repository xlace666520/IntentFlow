from models import new_state
from round1_enrollment import create_activity


ACTIVITY = "club-day"
ORGANIZER = "organizer-1"
STUDENT_A = "student-a"
STUDENT_B = "student-b"
STUDENT_C = "student-c"


def activity_state(capacity=1):
    state = new_state()
    create_activity(state, ORGANIZER, ACTIVITY, "社团开放日", capacity)
    return state
