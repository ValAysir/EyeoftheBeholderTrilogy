"""Test helper: make pygame.event.get() report QUIT after n calls (so a run() loop ends),
and optionally feed events first."""
def quit_after(pygame, n, first=()):
    real = pygame.event.get
    state = {"n": 0, "first": list(first)}
    def get(*a, **k):
        state["n"] += 1
        out = list(real(*a, **k))
        if state["first"]:
            out += [state["first"].pop(0)]
        if state["n"] >= n:
            out.append(pygame.event.Event(pygame.QUIT))
        return out
    pygame.event.get = get
    return lambda: setattr(pygame.event, "get", real)
