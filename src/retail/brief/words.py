"""What the model is told for the opening paragraph of a brief, and the checks on what it wrote.

The design: "Code computes the numbers, the model writes the text, code checks the text."
And: "Every number in a weekly brief is checked by code against the data. If the check
fails, the brief is published with numbers only."

The model is shown the figures of the week, each in one plain sentence that code wrote,
and the sentences in which the brief itself sets two things side by side. It is shown
nothing else: no row of a table, and nothing about a single customer.

The model is a small one. In the practice runs it wrote no sentences of its own from a list
of figures with their names: it copied the list. Handed each figure in a sentence, and
shown how two of them are joined, it writes a paragraph. So what the model adds is the
choice of what to say and how to join it, and the page of the step says so.

What it writes is text from outside, so it is trusted in nothing. The paragraph is shown
only if it passes every check of this file:

1. Its form: one paragraph of plain words, not too long, made of sentences. A line of the
   figures that is copied as it stands is no sentence: a sentence that begins with a
   number, a number with a colon in front of it or a capital letter right after it. A
   paragraph without any figure, or with a letter where a number belongs, is refused too.
2. Every number in it is a figure that the model was shown, written exactly as shown.
3. A sentence that uses a figure names what the figure counts, and says "last week" if the
   figure is about the week before. Two figures of two things stand in the order of the
   two things: so "the rule found 30.6% and the model 29.5%" is refused if 30.6% is the
   figure of the model. The same holds for a figure of this week next to one of last week.
   And a sentence about reduced prices holds only figures about reduced prices.
4. A sentence that says "more" or "fewer" sets two things side by side that the brief sets
   side by side, and says it the way the figures have it. "The highest" and the like are
   refused: code cannot check them.
5. It holds no amount in words that code cannot check, such as "half", "twice" or
   "slightly".
6. It holds no wording that the rules of the project rule out: nothing about sending
   something to customers, about the size of a discount, about money, about what customers
   did other than buying, about why something happened, what will happen or what changed
   from one week to another, and no advice.

A paragraph that fails is given back to the model once, with the reasons, as the assistant
of step 6.3 gives back a query. A second failure means a brief with numbers only.

The checks are strict on purpose, and they are no proof. A paragraph that passes uses real
figures next to the right words. Code cannot tell whether it is well written, or whether a
sentence without a number says something sensible.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from retail.brief import figures
from retail.brief.figures import Comparison, Figure, Figures

Messages = list[dict[str, str]]
# Something that asks the model: the conversation so far and the most that it may write.
Asker = Callable[[Messages, int], str]

# The paragraph may have this many words and sentences at most.
MOST_WORDS = 80
MOST_SENTENCES = 4
FEWEST_WORDS = 8
# The model is asked for fewer words than the check allows. A small model does not count
# its words: told 80, it wrote 81 in the first practice run.
WORDS_TO_ASK_FOR = 60
# The most that the model may write, in its own units ("tokens"): room for 80 words.
TOKENS_TO_WRITE = 220
# The model writes, and writes once more if its paragraph fails. There is no third try.
TRIES = 2

# The kinds of fault that a check can find. A brief with numbers only names the kinds, and
# never repeats what the model wrote.
FORM = "the form of the paragraph"
NOT_A_FIGURE = "a number that is no figure of the brief"
NOT_NAMED = "a figure that does not stand with what it counts"
COMPARISON = "a comparison that the figures do not support, or that code cannot check"
AMOUNT_IN_WORDS = "an amount in words, which code cannot check"
WORDING = "a wording that the rules of the project rule out"
KINDS = (FORM, NOT_A_FIGURE, NOT_NAMED, COMPARISON, AMOUNT_IN_WORDS, WORDING)

# Words that the model was shown with a number in them. They are taken out of a sentence
# before its numbers are read, so "the 52 weeks before" is no figure that is made up.
# "Top 10%" is another way to say "top tenth", which is how the top tenth is made.
PLAIN_PHRASES = ("52 weeks", "12 products", "top 10%")

# The words by which a sentence says which of the two weeks it is about. The days of the two
# weeks are added for each brief.
THIS_WEEK = ("this week", "current week", "coming week", "week ahead", "week after the data")
LAST_WEEK = ("last week", "previous week", "week before", "prior week", "past week")

# A number as a person writes it: 85,648 or 85648, 30.6% or 30.6 %.
A_NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?(?:\s?%)?")
PER_CENT = re.compile(r"\s*\b(?:per\s?cent|percent)\b", re.IGNORECASE)
END_OF_A_SENTENCE = re.compile(r"(?<=[.!?])\s+")

# Marks that belong to a list, a heading, a table or a link, and not to a paragraph.
MARKS = re.compile(r"[#*|`<>\[\]{}_~\\&@=^]|https?:|www\.")
# How a line of a list begins.
BEGINS_LIKE_A_LIST = re.compile(r"[-+]\s|\d+[.)]\s")
# The characters of a plain paragraph: the letters, digits and marks of a keyboard, and the
# curved quotes and long dashes that a writing program puts in their place.
CURVED = "\u2018\u2019\u201c\u201d\u2013\u2014\u2026"

# What stands in front of the first word of a sentence without being a word: a quote.
OPENS_A_SENTENCE = " \"'" + CURVED
# A capital letter right after a number, as in "30.6% Share of last week's buyers": that is
# a line of the figures with its number put in front.
A_CAPITAL_FOLLOWS = re.compile(r"\s+[A-Z]")
# A colon right in front of a number, as in "who stood in the top tenth: 30.6%": that is a
# line of the figures as it stands.
A_COLON_BEFORE = re.compile(r":\s*$")
# One capital letter that stands alone, as in "This week A customers have a score": the
# model copied a letter of the pattern that it was shown, where a number belongs. "I" is a
# word, and so is the first word of a sentence.
A_LETTER_ALONE = re.compile(r"(?<![A-Za-z0-9'\u2019-])[A-HJ-Z](?![A-Za-z0-9'\u2019-])")

# Words that say that one thing is more than another, or less.
MORE = (
    "more",
    "higher",
    "ahead",
    "beat",
    "beats",
    "beating",
    "better",
    "above",
    "larger",
    "greater",
    "bigger",
    "outperform",
    "outperforms",
    "outperformed",
    "exceed",
    "exceeds",
    "exceeded",
    "lead",
    "leads",
    "leading",
    "led",
    "stronger",
    "surpass",
    "surpasses",
    "surpassed",
    "surpassing",
    "outpace",
    "outpaces",
    "outpaced",
    "outpacing",
    "outperforming",
    "exceeding",
    "topped",
    "topping",
    "won",
    "wins",
)
LESS = (
    "fewer",
    "less",
    "lower",
    "behind",
    "below",
    "worse",
    "smaller",
    "trail",
    "trails",
    "trailed",
    "trailing",
    "lag",
    "lags",
    "lagged",
    "lagging",
    "weaker",
    "lost",
    "loses",
)
# "The highest" and the like set one thing against all others. Code checks two things side
# by side and no more, so it cannot check these. "At least" and the names "Bought most
# often" and "Best-sellers" are no such words.
THE_MOST = re.compile(
    r"\b(?:highest|lowest|largest|smallest|biggest|greatest|fewest|strongest|weakest)\b"
    r"|(?<!at )\bleast\b|\bthe most\b(?! often| recently)|\bthe best\b(?![- ]?sell)",
    re.IGNORECASE,
)
THAN = re.compile(r"\bthan\b", re.IGNORECASE)
# With one of these in the sentence, code cannot tell which way a comparison goes.
TURNS_IT_ROUND = re.compile(r"\b(?:not|never|neither|nor|without|unlike)\b|n't", re.IGNORECASE)

# Amounts in words. Code checks numbers, and cannot check these.
AMOUNTS_IN_WORDS = (
    r"\bhalf\b",
    r"\bhalves\b",
    r"\bthirds?\b",
    r"\bquarters?\b",
    r"\bfifths?\b",
    r"[a-z]\s?%",
    r"\bpercentage points?\b",
    r"\bsignificant\w*",
    r"\bsubstantial\w*",
    r"\bconsiderabl\w*",
    r"\bdramatic\w*",
    r"\bslight\w*",
    r"\bmarginal\w*",
    r"\bmargins?\b",
    r"\bsharp\w*",
    r"\b(?:far|much|well|way|vastly|barely|narrowly) (?:more|fewer|less|higher|lower|larger)\b",
    r"\b(?:far|much|well|way|vastly|barely|narrowly) (?:smaller|ahead|behind|above|below)\b",
    r"\btwice\b",
    r"\bdoubled?\b",
    r"\btripled?\b",
    r"\bhundreds?\b",
    r"\bthousands?\b",
    r"\bmillions?\b",
    r"\bdozens?\b",
    r"\bmajority\b",
    r"\bminority\b",
    r"\bmost of\b",
    r"\b(?:nearly|almost) (?:all|every|none)\b",
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten) (?:in|out of|of every)\b",
    r"\broughly\b",
    r"\bapproximately\b",
    r"\baround\b",
    r"\babout \d",
    r"\bnearly \d",
    r"\balmost \d",
    r"\bover \d",
    r"\bunder \d",
)

# Wordings that the rules of the project rule out, each with what it would be about.
RULED_OUT: tuple[tuple[str, str], ...] = (
    # Nothing is ever sent to anybody.
    (r"\bsen[dt]\b|\bsends\b|\bsending\b", "sending something"),
    (r"\be-?mails?\b|\bmail(?:s|ed|ing)?\b|\bnewsletters?\b|\bsms\b", "sending something"),
    (r"\bmessag\w*|\bnotif\w*|\bcampaigns?\b|\boutreach\b", "sending something"),
    (r"\breach(?:es|ed|ing)? out\b|\bcontact\w*|\btarget(?:s|ed|ing)\b", "sending something"),
    # Vouchers belong to another shop, and no size of a discount is ever named.
    (r"\bcoupons?\b|\bvouchers?\b", "vouchers"),
    (r"\d\s?%? (?:off|discounts?)\b|\bdiscounts? of\b|\bhalf price\b", "the size of a discount"),
    (r"\bprice cuts? of\b|\bper ?cent off\b", "the size of a discount"),
    # Sales are never given in a currency, and the brief holds no figure about money.
    (r"[$€£¥]|\bdollars?\b|\beuros?\b|\busd\b|\beur\b|\bsek\b|\bkron\w+|\bpounds?\b", "money"),
    (r"\brevenues?\b|\bprofits?\b|\bturnover\b|\bearn\w*|\bsales\b", "money"),
    # The data holds purchases only.
    (r"\bbrows\w*|\bclick\w*|\bvisit\w*|\bview(?:s|ed|ing)?\b|\bsearch\w*", "more than purchases"),
    (r"\bapps?\b|\bwebsites?\b|\bweb ?sites?\b|\bonline\b|\bsessions?\b", "more than purchases"),
    # A brief describes. It gives no reason, no forecast and no advice.
    (r"\bbecause\b|\bcaus\w+|\bthanks to\b|\bdue to\b|\bled to\b", "why something happened"),
    (r"\bdrove\b|\bdriven\b|\bdrives?\b|\beffects?\b|\bimpacts?\b", "why something happened"),
    (r"\bworks\b|\bworked\b|\bproves?\b|\bproof\b|\bproven\b", "why something happened"),
    (r"\bwill\b|\bwon't\b|\bgoing to\b|\bexpect\w*|\bforecast\w*|\bpredict\w*", "what will happen"),
    (r"\bguarantee\w*|\bcertain(?:ly)?\b", "what will happen"),
    # A brief sets no week against another: it has no figure for that.
    (r"\brose\b|\bris(?:e|es|en|ing)\b|\bfell\b|\bfall(?:s|en|ing)?\b", "a change over time"),
    (r"\bincreas\w*|\bdecreas\w*|\bgrew\b|\bgrow(?:s|n|th|ing)?\b", "a change over time"),
    (r"\bdeclin\w*|\bdrop(?:s|ped|ping)?\b|\b(?:up|down) from\b", "a change over time"),
    (r"\btrend\w*|\bimprov\w*|\bworsen\w*|\bgain(?:s|ed|ing)?\b", "a change over time"),
    (r"\bjump\w*|\bclimb\w*|\bsurg\w*|\bslump\w*|\bshr[aiu]nk\w*", "a change over time"),
    (r"\bshould\b|\bmust\b|\bought to\b|\brecommend\w*|\badvis\w*", "advice"),
    (r"\bneeds? (?:a |the )?discounts?\b|\bdeserv\w+", "advice"),
    # The order of the purchase model is an order, and the discount score is no chance.
    (r"\bchances?\b|\bprobab\w+|\bodds\b|\blikelihood\b", "a chance"),
    # The brief speaks for a retailer in general. Only its fixed part names the source.
    (r"h\s?&\s?m\b|\bhennes\b", "the name of a retailer"),
)


@dataclass(frozen=True)
class Problem:
    """One reason why a paragraph cannot be used: its kind, and a sentence for the model."""

    kind: str
    said: str


@dataclass(frozen=True)
class Try:
    """One paragraph that the model wrote, and what the checks found in it."""

    text: str
    problems: tuple[Problem, ...]


@dataclass(frozen=True)
class Written:
    """What came of asking the model: the paragraph that passed, if one did, and every try."""

    paragraph: str | None
    tries: tuple[Try, ...]

    @property
    def kinds(self) -> tuple[str, ...]:
        """The kinds of fault in the last try, in a fixed order. Empty if a paragraph passed."""
        if self.paragraph is not None or not self.tries:
            return ()
        found = {problem.kind for problem in self.tries[-1].problems}
        return tuple(kind for kind in KINDS if kind in found)


# ----------------------------------------------------------------------------------------
# What the model is told
# ----------------------------------------------------------------------------------------

# How a paragraph of a brief reads, with letters where the numbers go. A small model joins
# facts into sentences only if it is shown how. The letters stand for these figures, and a
# test fills them in for every week and makes sure that the checks pass what the model is
# shown as the way to write.
PATTERN_OF_THIS_WEEK = (
    "This week A customers have a score, and B of them stand in the top tenth of the "
    "purchase model."
)
PATTERN_OF_LAST_WEEK = (
    "Last week the top tenth of the purchase model held C of the buyers, more than the top "
    "tenth of the simple rule with D."
)
LETTERS_OF_THE_PATTERN = {
    "A": "this.customers",
    "B": "this.top_tenth",
    "C": "last.share_found_by_the_model",
    "D": "last.share_found_by_the_rule",
}

INSTRUCTIONS = (
    "You write the opening paragraph of a weekly brief for the marketing team of a fashion "
    "retailer. The brief is about one week. Below are the facts of the week, each in one "
    "plain sentence with a number that code worked out, and what the brief says about two "
    "things side by side.\n"
    "\n"
    "Write a paragraph of 2 or 3 sentences that says what stands out. Keep to these "
    "rules:\n"
    "- Build your sentences from the facts. You may join two facts in one sentence. "
    'Begin every sentence with "This week" or "Last week", as the facts do, and never '
    "with a number.\n"
    "- Use only numbers from the facts, written exactly as they stand there. Do not round "
    "a number, and do not work out a new one.\n"
    "- Keep each number next to the words that it stands with in its fact. A fact of last "
    "week stays a sentence about last week.\n"
    "- Write about reduced prices in a sentence of its own.\n"
    '- Compare two things only as a line under "Side by side" does. Make one comparison in '
    "a sentence, and name the larger of the two first.\n"
    "- Describe what the figures show. Do not say why, do not say what will happen, do not "
    "say that something rose or fell, and give no advice.\n"
    "- Write nothing about sending something to customers, about the size of a discount, "
    "about money, or about anything that customers did other than buying.\n"
    f"- One paragraph of plain text, at most {WORDS_TO_ASK_FOR} words. No heading, no list "
    "and no line break.\n"
    "\n"
    "This is how such a paragraph reads. The letters A to D stand for numbers of the "
    "facts:\n"
    f"{PATTERN_OF_THIS_WEEK} {PATTERN_OF_LAST_WEEK}\n"
    "If there is no fact of last week, write about this week only."
)
ONCE_MORE = "Write the paragraph once more, by the same rules."


def lines_for_the_model(found: Figures) -> str:
    """The figures of a brief, each in its sentence, and its comparisons, as the model
    reads them."""
    this = found.this_week
    lines = [f"The brief of the week from {figures.day(this.week)}.", "", "Facts:"]
    lines += [f"- {one.fact}" for one in found.for_the_model]
    lines += ["", "Side by side:"]
    if found.comparisons:
        lines += [f"- {one.sentence}" for one in found.comparisons]
    else:
        lines.append("- Nothing. This is the first week, and there is no week before it.")
    return "\n".join(lines)


def messages_of(found: Figures) -> Messages:
    """The conversation that asks for the paragraph."""
    return [
        {"role": "system", "content": INSTRUCTIONS},
        {"role": "user", "content": lines_for_the_model(found)},
    ]


def said_back(problems: Sequence[Problem]) -> str:
    """What the model is told when its paragraph cannot be used."""
    reasons = "\n".join(f"- {problem.said}" for problem in problems)
    return f"This paragraph cannot be used:\n{reasons}\n{ONCE_MORE}"


# ----------------------------------------------------------------------------------------
# The checks
# ----------------------------------------------------------------------------------------


def tidy(text: str) -> str:
    """The text of the model without the space around it."""
    return text.strip()


def sentences_of(text: str) -> list[str]:
    return [one for one in END_OF_A_SENTENCE.split(text.strip()) if one]


def as_written(number: str) -> str:
    """A number without its spaces and commas, so that 85,648 and 85648 are the same."""
    return re.sub(r"[\s,]", "", number)


def begins_with(word: str) -> str:
    """The pattern that finds a word where it begins, or a longer word that begins with it.

    Not in the middle of a word, and not in the middle of a number: "8 Jul" is not found in
    "18 Jul", and "Sep 2" is not found in "Sep 2020".
    """
    return r"(?<![a-z0-9])" + re.escape(word) + (r"(?![0-9])" if word[-1:].isdigit() else "")


def holds(sentence: str, word: str) -> bool:
    """Whether a sentence holds a word, or a longer word that begins with it."""
    return re.search(begins_with(word), sentence.lower()) is not None


def holds_one_of(sentence: str, words: Sequence[str]) -> bool:
    return any(holds(sentence, word) for word in words)


def place_of(sentence: str, words: Sequence[str]) -> int | None:
    """Where in a sentence the first of some words stands, or nothing if none does."""
    small = sentence.lower()
    places = [
        found.start()
        for word in words
        if (found := re.search(begins_with(word), small)) is not None
    ]
    return min(places) if places else None


def numbers_in(sentence: str, plain: Sequence[str]) -> list[tuple[str, int, int]]:
    """The numbers of a sentence: each as written, with where it begins and ends.

    The numbers of the plain phrases are left out: "the 52 weeks before" holds no figure.
    """
    text = sentence
    for phrase in plain:
        # Not in the middle of a longer number: "152 weeks" does not hold "52 weeks".
        text = re.sub(
            r"(?<![\d,.])" + re.escape(phrase) + r"(?![\d%])",
            lambda found: " " * len(found.group()),
            text,
            flags=re.IGNORECASE,
        )
    return [
        (as_written(found.group()), found.start(), found.end()) for found in A_NUMBER.finditer(text)
    ]


def nearest_mention(sentence: str, words: Sequence[str], begins: int, ends: int) -> int | None:
    """Where the mention of a thing stands that is nearest to a number, by characters."""
    small = sentence.lower()
    mentions = [
        (found.start(), found.end())
        for word in words
        for found in re.finditer(begins_with(word), small)
    ]
    if not mentions:
        return None

    def away(mention: tuple[int, int]) -> tuple[int, int]:
        gap = begins - mention[1] if mention[1] <= begins else max(mention[0] - ends, 0)
        return (gap, mention[0])

    return min(mentions, key=away)[0]


def plain_phrases(found: Figures) -> tuple[str, ...]:
    """The phrases with a number that the model was shown and that are no figures: the days
    of the two weeks, however they are written, their year, and the fixed phrases."""
    days = list(figures.day_in_other_words(found.this_week.week))
    years = [str(found.this_week.week.year)]
    if found.last_week is not None:
        days += figures.day_in_other_words(found.last_week.week)
        years.append(str(found.last_week.week.year))
    # The longest first, so that "1 Jul 2020" is taken out before "1 Jul".
    days.sort(key=len, reverse=True)
    return tuple(dict.fromkeys([*days, *PLAIN_PHRASES, *years]))


def words_of_the_weeks(found: Figures) -> dict[bool, tuple[str, ...]]:
    """The words by which a sentence names the week of the brief (False) and the week
    before it (True): the fixed words, and the days of the two weeks."""
    this = tuple(one.lower() for one in figures.day_in_other_words(found.this_week.week))
    last: tuple[str, ...] = ()
    if found.last_week is not None:
        last = tuple(one.lower() for one in figures.day_in_other_words(found.last_week.week))
    return {False: (*THIS_WEEK, *this), True: (*LAST_WEEK, *last)}


def _form(text: str) -> list[Problem]:
    problems = []
    words = text.split()
    if "\n" in text:
        problems.append(Problem(FORM, "It has a line break. Write one paragraph."))
    if MARKS.search(text) or BEGINS_LIKE_A_LIST.match(text):
        problems.append(Problem(FORM, "It has marks of a list, a heading or a link in it."))
    if not all(one in CURVED or (one.isascii() and one.isprintable()) for one in text):
        problems.append(Problem(FORM, "It has a character that a plain paragraph does not need."))
    if len(words) > MOST_WORDS:
        problems.append(
            Problem(FORM, f"It has more than {MOST_WORDS} words. Write fewer sentences.")
        )
    if len(words) < FEWEST_WORDS:
        problems.append(Problem(FORM, "It is too short to say anything."))
    if len(sentences_of(text)) > MOST_SENTENCES:
        problems.append(Problem(FORM, f"It has more than {MOST_SENTENCES} sentences."))
    return problems


def _sentences_of_its_own(text: str, plain: Sequence[str]) -> list[Problem]:
    """A paragraph is made of sentences with figures in them. A copied line of the figures
    is no sentence, and neither is a sentence with a letter where a number belongs.

    Found in the first practice run: the model put the number of a line in front of the
    line and called that a sentence, and the checks let it through.
    """
    problems = []
    sentences = sentences_of(text)
    numbers = [numbers_in(one, plain) for one in sentences]
    if not any(numbers):
        problems.append(
            Problem(FORM, "It holds no figure. Say what stands out with two or three figures.")
        )
    if any(
        found and not one[: found[0][1]].strip(OPENS_A_SENTENCE)
        for one, found in zip(sentences, numbers, strict=True)
    ):
        problems.append(
            Problem(
                FORM,
                "A sentence begins with a number. Begin every sentence with words, such as "
                '"This week" or "Last week".',
            )
        )
    if any(
        A_CAPITAL_FOLLOWS.match(one[ends:]) or A_COLON_BEFORE.search(one[:begins])
        for one, found in zip(sentences, numbers, strict=True)
        for _, begins, ends in found
    ):
        problems.append(
            Problem(
                FORM,
                "A number stands like a line of a table, with a colon in front of it or a "
                "capital letter after it. Write a plain sentence around each number.",
            )
        )
    for one in sentences:
        first_word = len(one) - len(one.lstrip(OPENS_A_SENTENCE))
        if any(found.start() != first_word for found in A_LETTER_ALONE.finditer(one)):
            problems.append(
                Problem(
                    FORM,
                    "A letter stands where a number belongs. Use the numbers of the lines.",
                )
            )
            break
    return problems


def _fault_of(
    figure: Figure, number: str, sentence: str, weeks: dict[bool, tuple[str, ...]]
) -> tuple[int, Problem] | None:
    """Why a figure does not fit the sentence that it stands in, or nothing if it does.

    With the fault comes how far the figure got: a fault that is found later is the more
    telling one if a number can be the figure of two lines.
    """
    if not all(holds_one_of(sentence, group) for group in figure.words):
        needed = " and ".join(" or ".join(f'"{word}"' for word in group) for group in figure.words)
        return 0, Problem(
            NOT_NAMED,
            f"The sentence with {number} does not say what the figure counts. It has to "
            f"hold {needed}.",
        )
    if holds_one_of(sentence, figures.REDUCED) and figures.REDUCED not in figure.words:
        return 1, Problem(
            NOT_NAMED,
            f"The figure {number} is not about reduced prices, and its sentence is. Write "
            "about reduced prices in a sentence of its own.",
        )
    about_last_week = holds_one_of(sentence, weeks[True])
    if figure.last_week and not about_last_week:
        return 2, Problem(
            NOT_NAMED,
            f'The figure {number} is about last week, and its sentence does not say "last week".',
        )
    if not figure.last_week and about_last_week and not holds_one_of(sentence, weeks[False]):
        return 2, Problem(
            NOT_NAMED,
            f"The figure {number} is about this week, and its sentence speaks of last week "
            'only. Say "this week" with it.',
        )
    return None


def _numbers(
    sentence: str,
    shown: Sequence[Figure],
    plain: Sequence[str],
    weeks: dict[bool, tuple[str, ...]],
) -> list[Problem]:
    problems = []
    # The figures of the sentence that can be only one figure, with where they stand.
    sure: list[tuple[Figure, int, int]] = []
    for number, begins, ends in numbers_in(sentence, plain):
        same = [one for one in shown if as_written(one.shown) == number]
        if not same:
            problems.append(
                Problem(
                    NOT_A_FIGURE,
                    f"The number {number} is not one of the figures. Use a figure exactly "
                    "as it is written.",
                )
            )
            continue
        if len(same) == 1:
            sure.append((same[0], begins, ends))
        # One number can be the figure of two lines, such as two shares of 4.4%. It is
        # taken as the one that fits the sentence, and refused if neither does.
        faults = [_fault_of(one, number, sentence, weeks) for one in same]
        if all(fault is not None for fault in faults):
            problems.append(
                max((fault for fault in faults if fault), key=lambda fault: fault[0])[1]
            )
    return problems + _order(sentence, sure, weeks)


# "54,241 of the 987,146": the words between a part and the whole that it is a part of.
PART_OF = re.compile(
    r"\s*(?:out of|of|among)(?: (?:the|all|those|these|this week's|last week's))?\s*",
    re.IGNORECASE,
)


def _first_from(sentence: str, words: Sequence[str], place: int) -> int | None:
    """Where the first of some words stands at or after a place in a sentence."""
    small = sentence.lower()
    places = [
        found.start()
        for word in words
        for found in re.finditer(begins_with(word), small)
        if found.start() >= place
    ]
    return min(places) if places else None


def _out_of_order(
    sentence: str,
    earlier: tuple[Figure, int, int],
    later: tuple[Figure, int, int],
    weeks: dict[bool, tuple[str, ...]],
) -> str | None:
    """What two figures of a sentence are out of order by: their things, their weeks, or
    nothing at all."""
    (one, begins, ends), (other, other_begins, other_ends) = earlier, later
    if one.words[0] != other.words[0] and one.is_a_share == other.is_a_share:
        if PART_OF.fullmatch(sentence[ends:other_begins]):
            # "98,720 of the 987,146 customers with a score stand in the top tenth": the
            # whole comes second and has to be followed by its own thing, before the thing
            # of the part.
            own = _first_from(sentence, other.words[0], other_ends)
            of_the_part = _first_from(sentence, one.words[0], other_ends)
            if own is None or (of_the_part is not None and of_the_part < own):
                return "things"
        else:
            first = nearest_mention(sentence, one.words[0], begins, ends)
            second = nearest_mention(sentence, other.words[0], other_begins, other_ends)
            if first is not None and second is not None and first > second:
                return "things"
    if one.last_week != other.last_week:
        first = nearest_mention(sentence, weeks[one.last_week], begins, ends)
        second = nearest_mention(sentence, weeks[other.last_week], other_begins, other_ends)
        if first is not None and second is not None and first > second:
            return "weeks"
    return None


def _order(
    sentence: str, sure: Sequence[tuple[Figure, int, int]], weeks: dict[bool, tuple[str, ...]]
) -> list[Problem]:
    """Two figures have to stand in the order of what they count.

    Each figure goes with the nearest mention of its thing. If two counts, or two shares,
    belong to two things, the thing of the earlier one has to be named before the thing of
    the later one. So "the rule found 30.6% and the model 29.5%" is refused where 30.6% is
    the figure of the model. A count next to a share is left alone: "30.6% of the 85,648
    buyers stood in the top tenth of the model" is in order. The weeks are treated in the
    same way: a figure of this week next to one of last week.
    """
    for place, earlier in enumerate(sure):
        for later in sure[place + 1 :]:
            what = _out_of_order(sentence, earlier, later, weeks)
            if what is not None:
                return [
                    Problem(
                        NOT_NAMED,
                        f"The figures {earlier[0].shown} and {later[0].shown} stand in "
                        f"another order than the two {what} that they belong to. Put each "
                        "figure right next to what it counts.",
                    )
                ]
    return []


def _has(sentence: str, words: Sequence[str]) -> bool:
    return any(re.search(rf"\b{re.escape(word)}\b", sentence, re.IGNORECASE) for word in words)


def _comparison(sentence: str, comparisons: Sequence[Comparison]) -> list[Problem]:
    found = THE_MOST.search(sentence)
    if found:
        return [
            Problem(
                COMPARISON,
                f'A sentence says "{found.group().lower()}", which code cannot check. Compare '
                'two things only, as a line under "Side by side" does.',
            )
        ]
    more, less = _has(sentence, MORE), _has(sentence, LESS)
    if not more and not less:
        if THAN.search(sentence):
            return [
                Problem(
                    COMPARISON,
                    'A sentence compares with "than" in a way that code cannot check. Use '
                    '"more" or "fewer".',
                )
            ]
        return []
    if more and less:
        return [Problem(COMPARISON, "A sentence compares in two ways. Make one comparison.")]
    if TURNS_IT_ROUND.search(sentence):
        return [Problem(COMPARISON, 'A sentence compares with "not" in it. Say it plainly.')]
    both_named = []
    for one in comparisons:
        first, second = place_of(sentence, one.first), place_of(sentence, one.second)
        if first is not None and second is not None and first != second:
            both_named.append((one, first < second))
    if not both_named:
        return [
            Problem(
                COMPARISON,
                'A sentence compares two things that no line under "Side by side" compares.',
            )
        ]
    for one, first_is_named_first in both_named:
        # The sentence says that the thing it names first is more, or that it is less.
        says_the_first_is_ahead = first_is_named_first == more
        said = figures.FIRST if says_the_first_is_ahead else figures.SECOND
        if one.ahead != said:
            return [
                Problem(
                    COMPARISON,
                    "A sentence compares the other way round than the figures. The brief "
                    f'says: "{one.sentence}" Name the larger of the two first.',
                )
            ]
    return []


def _amounts_in_words(text: str) -> list[Problem]:
    for pattern in AMOUNTS_IN_WORDS:
        found = re.search(pattern, text, re.IGNORECASE)
        if found:
            return [
                Problem(
                    AMOUNT_IN_WORDS,
                    f'"{found.group()}" is an amount in words. Use a figure, or leave it out.',
                )
            ]
    return []


def _wording(text: str) -> list[Problem]:
    problems, seen = [], set()
    for pattern, about in RULED_OUT:
        found = re.search(pattern, text, re.IGNORECASE)
        if found and about not in seen:
            seen.add(about)
            problems.append(
                Problem(
                    WORDING,
                    f'"{found.group()}" is about {about}, which a brief leaves out.',
                )
            )
    return problems


def check(text: str, found: Figures) -> tuple[Problem, ...]:
    """Every reason why a paragraph cannot be used. Empty if it can."""
    text = PER_CENT.sub("%", tidy(text))
    if not text:
        return (Problem(FORM, "There is no paragraph."),)
    problems = _form(text)
    plain = plain_phrases(found)
    weeks = words_of_the_weeks(found)
    problems += _sentences_of_its_own(text, plain)
    for sentence in sentences_of(text):
        problems += _numbers(sentence, found.for_the_model, plain, weeks)
    for sentence in sentences_of(text):
        problems += _comparison(sentence, found.comparisons)
    problems += _amounts_in_words(text)
    problems += _wording(text)
    return tuple(problems)


# ----------------------------------------------------------------------------------------
# Asking the model
# ----------------------------------------------------------------------------------------


def write(found: Figures, ask: Asker) -> Written:
    """Ask the model for the paragraph, check it, and ask once more if it fails."""
    messages = messages_of(found)
    tries: list[Try] = []
    for _ in range(TRIES):
        text = tidy(ask(messages, TOKENS_TO_WRITE))
        problems = check(text, found)
        tries.append(Try(text, problems))
        if not problems:
            return Written(text, tuple(tries))
        messages = [
            *messages,
            {"role": "assistant", "content": text},
            {"role": "user", "content": said_back(problems)},
        ]
    return Written(None, tuple(tries))


def first_that_passes(texts: Sequence[str], found: Figures) -> Written:
    """Check paragraphs that were written elsewhere, and take the first one that passes.

    The job that shows a brief runs no model. It is handed what the model wrote on another
    machine, and checks every word of it again.
    """
    tries: list[Try] = []
    for text in texts[:TRIES]:
        text = tidy(text)
        problems = check(text, found)
        tries.append(Try(text, problems))
        if not problems:
            return Written(text, tuple(tries))
    return Written(None, tuple(tries))
