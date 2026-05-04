import time
import random

def random_delay(a=1.0, b=2.5):
    """Short human-like pause. Reduced from 4-6s to 1-2.5s for speed."""
    time.sleep(random.uniform(a, b))
