"""Fixed Tempo slack scores, verified against the Windows DLL's scorer."""

# Code 7022, over the seven Tempo slots. The original measures circular
# category distance, not BPM difference. Each row is indexed by signed
# category difference modulo seven.
TEMPO_SCORES = {
    0: (100, 0, 0, 0, 0, 0, 0),
    25: (100, 16, 0, 0, 0, 0, 16),
    50: (100, 63, 16, 1, 1, 16, 63),
    75: (100, 91, 69, 52, 52, 69, 91),
    100: (100, 100, 100, 100, 100, 100, 100),
}


def tempo_score(tag, target, slack=0):
    scores = TEMPO_SCORES[slack]
    return scores[(tag - target) % len(scores)]


def effective_tempo_slack(target, slack):
    """The 126-bpm catalog slot has no exact rows; original code clamps to 25."""
    return max(25, slack) if target == 1 else slack
