"""WHOLE_SENTENCE (2026-12-31): « Pourquoi la lampe s'allume près d'un aimant qui bouge ? » was one word too long once « (2/4) » was
added: the program cut the word and put the « ? » back, and « … près d'un aimant qui ? » was published. A text too long is
shortened at one of its own breaks, or says that it is cut (« … »); it is never closed as if it were whole."""
import re

BREAKS = re.compile(r"\s+[—–|·-]\s+|\s*:\s+")
HANGING = re.compile(r"(?:[\s,;:«(–—-]+|\s(?:à|au|aux|avec|ce|ces|cette|d'un|d'une|dans|de|des|dont|du|en|est|et|la|le|les|leur|mais|ne|on|ou|où|par|pas|"
                     r"plus|pour|près|qu'un|qu'une|que|qui|quand|sa|sans|se|ses|si|son|sous|sur|un|une)|\s[ldnscmjtLDNSCMJT]['’])$", re.I)


def pieces(text):
    """« Maxwell — Pourquoi… ? » -> its parts, each able to stand alone."""
    found = [p.strip() for p in BREAKS.split(text) if len(p.strip()) > 5]
    return [p[0].upper() + p[1:] for p in found] if len(found) > 1 else []


def shortened(text, most):
    """The text in `most` characters at most: whole when it fits, else its first part, else its first words and « … »."""
    text = " ".join(str(text or "").split())
    if len(text) <= most:
        return text
    fits = [p for p in pieces(text) if len(p) <= most]
    if fits:
        return fits[0]
    cut = text[:most]                                    # one character kept for « … »
    cut = cut.rsplit(" ", 1)[0] if " " in cut else cut[:-1]
    while HANGING.search(cut):
        cut = HANGING.sub("", cut)
    return cut.rstrip(" ?!.") + "…"
