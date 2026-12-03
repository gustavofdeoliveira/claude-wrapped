"""Shared data model and helpers for claude-wrapped (standard library only)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Message:
    ts: datetime  # timezone-aware, UTC
    role: str     # "user" | "assistant"
    text: str = ""


@dataclass
class Conversation:
    id: str
    source: str                # "code" | "export"
    title: str | None = None
    messages: list[Message] = field(default_factory=list)
    code_langs: dict[str, int] = field(default_factory=dict)
    extra: dict = field(default_factory=dict)


def parse_ts(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, (int, float)):
        secs = value / 1000 if value > 1e11 else value
        return datetime.fromtimestamp(secs, tz=timezone.utc)
    s = str(value).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    # trim fractional seconds beyond microseconds, which fromisoformat rejects on older Pythons
    s = re.sub(r"(\.\d{6})\d+", r"\1", s)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


# --- tiny stopword-based language guesser -------------------------------------------------

STOPWORDS = {
    "pt": "de que não nao para com uma os no na por mais como mas foi ao ele das tem à seu sua ou ser quando muito nos já está eu também só pelo pela até isso ela entre era depois sem mesmo aos ter seus quem nas me esse eles estão você voce tinha foram essa num nem suas meu às minha têm numa pelos elas havia seja qual será nós tenho lhe deles essas esses pelas este fosse dele tu te vocês vos lhes meus minhas teu tua teus tuas nosso nossa quero queria fazer pode preciso vamos ta tá tô aqui agora então entao porque",
    "en": "the be to of and a in that have i it for not on with he as you do at this but his by from they we say her she or an will my one all would there their what so up out if about who get which go me when make can like time no just him know take people into year your good some could them see other than then now look only come its over think also back after use two how our work first well way even new want because any these give day most us is are was were please should",
    "es": "el la de que y en los se del las un por con no una su para es al lo como más pero sus le ya o este sí porque esta entre cuando muy sin sobre también me hasta hay donde quien desde todo nos durante todos uno les ni contra otros ese eso ante ellos e esto mí antes algunos qué unos yo otro otras otra él tanto esa estos mucho quienes nada muchos cual poco ella estar estas algunas algo nosotros quiero puedes hacer necesito",
    "fr": "le la les de des du un une et est en que qui dans pour pas sur au avec ce il elle on ne se plus par je tu nous vous ils elles mais ou son sa ses leur leurs mon ma mes ton ta tes cette ces aux été être avoir fait faire comme tout bien très peut aussi",
    "de": "der die das und ist nicht ein eine zu den von mit sich des auf für im dem es auch als an er so wie wir sie ich du ihr aber oder wenn noch nach bei aus wird werden kann können sind war hat haben mein dein bitte",
    "it": "il lo la i gli le di che e è un una per non in con su da del della dei delle come ma più anche se ci si mi ti ho hai ha sono questo questa quello molto tutto fare essere avere voglio puoi",
}
_ALL = {lang: set(words.split()) for lang, words in STOPWORDS.items()}
# keep only words that belong to a single language, so pt/es/it overlaps ("de", "que", "para") don't blur the guess
_SW = {lang: {w for w in ws if all(w not in o for l2, o in _ALL.items() if l2 != lang)} for lang, ws in _ALL.items()}
WORD_RE = re.compile(r"[a-zà-ÿ']+", re.IGNORECASE)


def guess_language_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for w in WORD_RE.findall(text.lower()):
        for lang, sw in _SW.items():
            if w in sw:
                counts[lang] = counts.get(lang, 0) + 1
    return counts


def strip_code(text: str) -> str:
    return re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
