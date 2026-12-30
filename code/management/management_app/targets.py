"""Targets that the console compares measured times with."""

# From the end of the caller's sentence to the first audio of the answer.
VOICE_ANSWER_TARGET_SECONDS = 2.0
# With fewer turns, a percentile is little more than the slowest single answer.
MIN_VOICE_TURNS = 20
# With fewer answers in a group, one slow answer alone would decide the time of 90 %.
MIN_ANSWERS = 10
