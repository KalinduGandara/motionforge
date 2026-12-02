# Example 8 — Escape or Freeze (Twinkle Star)

Balls drop one by one through a small opening at the top of a circle. Every impact plays the next note of *Twinkle, Twinkle, Little Star*.

- **Ball #1** freezes, sticks, and grays out on its 1st hit.
- **Ball #2** bounces 2 times before freezing and graying out.
- **Ball #3** bounces 3 times before freezing, and so on up to **10 balls**.
- High restitution (`1.12`) lets balls jump high enough to escape back out through the top opening.
- Escape within 10 balls → **WIN**; all 10 balls frozen inside → **FAIL**.

## Commands

```bash
# Preview interactively with live Twinkle Star audio
motionforge preview examples/escape_freeze/scene.py

# Render 1080x1920 60 FPS MP4 (default seed=10 wins dramatically on ball #9 at ~28s)
motionforge render examples/escape_freeze/scene.py --output output/escape_freeze.mp4

# Try other deterministic outcomes:
motionforge render examples/escape_freeze/scene.py --seed 5 --output output/escape_freeze_win7.mp4   # Win on ball #7 (~22s)
motionforge render examples/escape_freeze/scene.py --seed 4 --output output/escape_freeze_fail.mp4   # Fail (all 10 stuck)
```
