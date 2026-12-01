"""議長の発言から、自国の代表としての部分を切り出す。

発言データの `procedural` は発言の行ごとに1つしか付かない。議長が途中で立場を切り替えた発言では、
進行の言葉と自国の発言が同じ行に入っている。本文の目印の文言で切り分ける。

find_switch(speech)          自国の資格に切り替える文言の位置
national_statement(speech)   自国の代表として述べた部分の本文
"""
import re

# 自国の資格に切り替える文言
# 2026-11-12 に2度広げた：
#   - 国名が the で始まる場合（of the Russian Federation など）、長い役職名、肩書の途中の改行、for [国名]、of my country, [国名]
#   - in my capacity of …、a representative、representative の誤記、iu my capacity、on behalf of [国名]／the Government of [国名]、comments as President of [国名]
#   - 国の資格でない名乗り（理事会・総会の議長、委員会の議長など）は除く。in my national capacity as President of the Security Council も除く
# 2026-11-13：文頭の In my national capacity（大文字）と、in my own national capacity を拾っていなかった → 拾う
_NOT_NATIONAL = (r"(?!President\s+of\s+the\s+(?:Security\s+)?Council|President\s+of\s+the\s+General\s+Assembly|President\b(?!\s+of\s)|Chair(?:man|woman|person)?\b|Vice[- ]Chair|Co-[Cc]hair|"
                 r"Coordinator|Facilitator|Rapporteur)")
_REP = r"repres\w{2,10}ive"
_TITLE_OF = r"[A-Z][A-Za-z ,\-’'\n]{2,110}?\s(?:of|for)\s+(?:the\s+|my\s+country,\s+)?[A-Z]"
NAT = re.compile(
    r"(?:[Ss]peaking(?:\s+now)?\s+(?:as|in\s+my\s+capacity\s+as)(?:\s+the|\s+a)?\s+" + _NOT_NATIONAL + r"(?:" + _REP + r"|[A-Z][A-Za-z ]{2,40})\s+of\s+(?:the\s+)?[A-Z])"
    r"|(?:[Ii]n\s+my(?:\s+own)?\s+national\s+capacity(?!\s+as\s+(?:the\s+)?President\s+of\s+the))"
    r"|(?:[Ii][nu]\s+my(?:\s+own)?(?:\s+national)?\s+capacity\s+(?:as|of)(?:\s+the|\s+a)?\s+" + _NOT_NATIONAL + r"(?:" + _REP + r"|" + _TITLE_OF + r"))"
    r"|(?:I\s+(?:shall|will|should like to|would like to|wish to)(?:\s+now)?\s+(?:make|speak|say|add)[^.,]{0,80}?\s+as(?:\s+the|\s+a)?\s+" + _REP + r"\s+of\s+(?:the\s+)?[A-Z])"
    r"|(?:(?:statement|remarks?|comments?)\s+as(?:\s+the)?\s+" + _NOT_NATIONAL + r"[A-Z][A-Za-z ,\-’']{2,80}?\s+of\s+(?:the\s+)?[A-Z])"
    r"|(?:(?:statement|remarks?|comments?)\s+on\s+behalf\s+of\s+(?:the\s+Government\s+of\s+)?(?!Council|Security|Member|Members)[A-Z][a-z]+)"
    r"|(?:[Aa]s(?:\s+the|\s+a)?\s+" + _REP + r"\s+of\s+(?:the\s+)?[A-Z][A-Za-z' \-]{2,50},?\s+I\s)"
)

# ---------- 新しい切り出し（2026-11-12） ----------
# 文の境界：句点のあとの空白か、改行。Mr. などの略語のあとは境界にしない
_BOUND = re.compile(r"(?<!Mr\.)(?<!Mrs\.)(?<!Ms\.)(?<!Dr\.)(?<!St\.)(?<!No\.)(?<=[.!?])\s+|\n+")
_DUTY = r"(?:functions?|functional|duties|role|capacity|position|responsibilities)"
# 議長の職務に戻る文言
_RETURN = re.compile(r"\bI(?:\s+\w+){0,6}\s+resume\s+my\s+" + _DUTY + r"(?:\s+as)?\s+(?:the\s+)?[Pp]resident"
                     r"|\b[Rr]esuming\s+my\s+" + _DUTY + r"\s+as\s+(?:the\s+)?[Pp]resident"
                     r"|\b[Rr]eturn(?:ing)?\s+to\s+my\s+" + _DUTY + r"(?:\s+as)?\s+(?:the\s+)?[Pp]resident"
                     r"|\b[Ss]peaking(?:\s+again)?\s+as(?:\s+the)?\s+President\s+of\s+the\s+(?:Security\s+)?Council")
# 文頭にあれば、そこから先は進行（次の発言者の紹介、採決、議長声明の読み上げ、閉会）
_PROC_HEAD = re.compile(
    r"I (?:shall |will |would like to |should like to )?(?:now )?(?:have the honour to )?(?:give the floor|call (?:on|upon) (?:the (?:next|representative|distinguished)|Mr\.|Ms\.|Mrs\.|His|Her)"
    r"|invite [^.]{0,100}? to take the floor|put (?:the draft|it|to the vote))"
    r"|The next speaker\b|There are no (?:more|further) (?:speakers|names)|The meeting (?:rose|is adjourned|was adjourned|was suspended|is suspended)"
    r"|The Security Council has thus concluded|(?:Following|After) consultations[^.]{0,200}following statement|I have been authori[sz]ed[^.]{0,200}following statement"
)
# 切り替えを告げるだけの文（中身はない。議長でない発言には対応する文がないので落とす）。謝辞などの中身が同じ文にあれば落とさない
_DECL = re.compile(r"^[:\s]*(?:[A-Z][^.!?]{0,60}, )?I (?:(?:shall|will|should|would|wish)(?: now)?(?: like)?(?: to)?(?: now)?|now) "
                   r"(?:speak|address (?:the Council|the Security Council|you)|take the floor"
                   r"|(?:have the (?:privilege|honour|honor|pleasure) of making|make|deliver|offer|add)(?: a| an| some| a few| several)?(?: very)?(?: brief| short| further| introductory| national)* "
                   r"(?:statement|remarks?|comments?|observations?|explanation of vote))\b[^.!?]{0,200}[.!?]?$")
_DECL_HAS_CONTENT = re.compile(r"\b(?:thank|welcome|congratulat|express|commend|and I\b|and we\b)", re.I)
# 切り替えではない名乗り：あとで話す・話さないという予告、以前の発言への言及
_NOT_NOW = re.compile(r"\b(?:forego|forgo|instead of|was supposed to|reserve|later|I posed|posed in my|raised in my|at the last meeting|at a later|"
                      r"will not (?:make|be making)|shall not (?:make|be making)|refrain from)\b", re.I)

# 国の資格でない名乗り（制裁委員会などの議長の代理として、または、常駐代表で委員会の議長として）。切り替えとしない。
# 名乗りそのものを見る（切り替えの文言から、その文の終わりまで）。文の中で委員会に触れているだけの発言は、除かない
_COMMITTEE = re.compile(r"\brepres\w{2,10}ive\s+of\s+the\s+Chair\b"
                        r"|\bcapacity\s+as\s+[^.;:]{0,120}?\band\s+Chair(?:man|woman|person)?\s+of\s+the\s+(?:Security\s+Council\s+)?(?:Committee|Working\s+Group)")


def _sent_start(t, pos):
    last = 0
    for b in _BOUND.finditer(t, 0, pos):
        last = b.end()
    return last


def _sent_end(t, pos):
    b = _BOUND.search(t, pos)
    return b.start() if b else len(t)


def find_switch(speech):
    """自国の資格に切り替える文言（いまここで切り替えるもの）の位置を返す。なければ None。

    予告や回顧の文（「自国の発言はあとで」「自国の資格でたずねた質問に」）と、引用の中（読み上げた書簡の中の名乗り）は飛ばす。"""
    for m in NAT.finditer(speech):
        s, e = _sent_start(speech, m.start()), _sent_end(speech, m.end())
        # 予告・回顧の文は飛ばす。ただし、あとで議長の職務に戻る文言があれば、実際に自国の発言をしている（「省くつもりだったが」と言って続ける例）
        if _NOT_NOW.search(speech[s:e]) and not _RETURN.search(speech, m.end()):
            continue
        if _COMMITTEE.search(speech[m.start():e]):          # 委員会の議長・その代理としての名乗り
            continue
        # 引用の中か：直前の引用符が開きなら中。読み上げた文書は、段落ごとに開きの引用符が付き、閉じは最後だけなので、数では比べない
        if speech.rfind("“", 0, m.start()) > speech.rfind("”", 0, m.start()):
            continue
        return m
    return None


def national_statement(speech, keep_declaration=False, topic=""):
    """議長の行から、自国の代表として述べた部分を取り出す。-> (本文, 切り替えを告げるだけの文を落としたか)

    始まり：自国の資格に切り替える文言を含む文の頭（それより前は、進行の言葉や、議長として読み上げた文書）。
    終わり：議長の職務に戻る文言を含む文の頭、または進行の文（次の発言者の紹介、採決、議長声明の読み上げ）の頭。
            topic を渡すと、議題の見出しの行（その行が topic と同じ）でも止める。
    切り替える文言がなければ空を返す。"""
    m = find_switch(speech)
    if not m:
        return "", False
    start = _sent_start(speech, m.start())
    dropped = False
    first_end = _sent_end(speech, m.end())
    first = " ".join(speech[start:first_end].split())
    if not keep_declaration and _DECL.match(first) and not _DECL_HAS_CONTENT.search(first):
        nb = _BOUND.search(speech, first_end)
        start = nb.end() if nb else len(speech)
        dropped = True
    stop = len(speech)
    r = _RETURN.search(speech, m.end())
    if r:
        stop = _sent_start(speech, r.start())
    for p in _PROC_HEAD.finditer(speech, max(start, m.end())):
        if p.start() >= stop:
            break
        if _sent_start(speech, p.start()) == p.start():      # 文頭にあるものだけ
            stop = p.start()
            break
    if topic and len(topic.strip()) >= 8:                   # 議題の見出しの行（発言のあとに、議題の文字が続いている行）
        h = re.compile(r"^[ \t]*" + re.escape(topic.strip()) + r"[ \t]*$", re.M).search(speech, max(start, m.end()))
        if h and h.start() < stop:
            stop = h.start()
    body = re.sub(r"\(?\bThe President\s*:\s*", " ", speech[start:stop])      # 途中に残った発言者の見出し
    return " ".join(body.split()), dropped
