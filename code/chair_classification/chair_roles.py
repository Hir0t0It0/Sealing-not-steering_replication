"""主宰者が自国の代表として発言するときの区分を決める。

  minister  首脳・副大統領・副首相・閣僚（Minister for/of …、Secretary of State、President of [国]、Prime Minister など）
  junior    定義の外の高官（Deputy Minister、Deputy Foreign Minister、Vice-Minister、Minister of State、Under-Secretary など）
  diplomat  Permanent Representative、Ambassador など
  unknown   決められない
  ""        自国の資格に切り替える文言がない

chair_role(text)                 名乗りだけで決める（2026-11-12 に直した。別人の肩書を拾わないよう、切り替えの文の中だけを見る）
chair_role_combined(text, index_gov, index_rep, index_name, index_position, meeting_num)   名乗り＋索引。名乗りに位の語がない（representative、in my national capacity）ときは、索引の印で決める

2026-11-12 に直した誤り：
  - 名乗りのうしろ 260字を見ていたので、次の文の、別人の肩書（歓迎した特別代表、他国の外相）を拾っていた → 切り替えの文の中だけを見る
  - 「representative of X」を外交官としていた。representative は発言の資格で、位ではない（外相もこの資格で話す） → 名乗りだけでは決めず、索引の印を使う
  - Deputy Prime Minister for Foreign Affairs が「定義の外」になっていた → 副首相は閣僚などに入れる

2026-11-13 に直した誤り：
  - Deputy Foreign Minister が「閣僚など」になっていた（Foreign Minister に当たっていた） → 定義の外
  - 定義の外の高官が主宰した会合で、複数の人をまとめた行が「外交官」になっていた → unknown
  - 名簿で閣僚と確かめた会合（chair_fixes の CORE）で、名乗りの語が定義の外に当たる場合（UAE の Minister of State） → 閣僚など
  - Minister of State と名乗り、索引の印が閣僚など（1人の行）の発言（UAE。CORE にない会合） → 閣僚など
  - Secretary of Foreign Affairs（メキシコの外相）を読めなかった → 閣僚など
  - Foreign Secretary of India／Pakistan（外務次官。官僚）が、索引の印で閣僚など・外交官になっていた → 定義の外
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chair_fixes import CORE_ALL, GOV_WRONG, JUNIOR_ALL  # noqa: E402
from speech_segments import _sent_end, _sent_start, find_switch  # noqa: E402

JUNIOR = re.compile(r"\b(Foreign Secretary of (?:the (?:Islamic )?Republic of )?(?:India|Pakistan|Bangladesh|Nepal|Sri Lanka)|Deputy Minister|Deputy (?:Foreign|Foreign Affairs|External Affairs|Defen[cs]e|Finance) Minister|Vice[- ](?:Foreign|Foreign Affairs) Minister|Vice[- ]Minister|Minister of State|State Minister|Under[- ]Secretary|State Secretary|Parliamentary|Deputy Secretary|"
                    r"Assistant (?:Minister|Secretary)|Special (?:Envoy|Representative)|Chief of Cabinet|Principal Secretary|Permanent Secretary|Secretary[- ]General of the Ministry)", re.I)
CORE = re.compile(r"\b(Prime Minister|Deputy Prime Minister|Minister (?:for|of)\b|Minister,|Foreign Minister|Secretary of State|Secretary of (?:the Treasury|Energy|Defen[cs]e|Commerce|Homeland)|Attorney General|Secretary (?:for|of) Foreign|President of (?!the (?:Security )?Council)|"
                  r"Vice[- ]President|Head of State|Head of Government|Chancellor|Federal Councillor|Minister\b)", re.I)
DIPLOMAT = re.compile(r"\b(Permanent Representative|Ambassador|Charg[ée])", re.I)
_EXPLICIT = re.compile(r"\b[Ii][nu] my (?:own )?(?:national )?capacity (?:as|of)\b|\b[Ss]peaking(?: now)? as\b|\b(?:statement|remarks?|comments?) as\b|\bas (?:the |a )?(?:Permanent )?[Rr]epres\w+")
_TITLE = re.compile(r"\b(?:[Ii][nu] my (?:own )?(?:national )?capacity (?:as|of)|[Ss]peaking(?: now)? as|as)(?: the| a)? (.*)")
REP = re.compile(r"\brepres\w{2,10}ive\b", re.I)


def _title(text):
    """切り替えの文の中の名乗り（なければ None）。"""
    m = find_switch(text)
    if not m:
        return None
    # 切り替えの文言を含む1文の中だけを見る（次の文の、別人の肩書を拾わない）
    sent = " ".join(text[_sent_start(text, m.start()): _sent_end(text, m.end())].split())
    x = _EXPLICIT.search(sent)
    if not x:
        return ""           # in my national capacity、on behalf of [国名] など。位の語がない
    c = _TITLE.search(sent, x.start())
    title = c.group(1) if c else sent[x.start():]
    return re.split(r"\b(?:I |and I|to |, I)", title)[0][:160]


def chair_role_detail(text):
    """名乗りだけで決める。-> minister / junior / diplomat / rep（representative とだけ名乗る）/ unknown / ''"""
    title = _title(text)
    if title is None:
        return ""
    if re.search(r"\bDeputy Prime Minister\b", title, re.I) and not re.search(r"\bDeputy Minister\b", title, re.I):
        return "minister"
    if re.search(r"Minister of State and (?:of )?Foreign Affairs", title, re.I):      # 1つの職名（ポルトガルなど）。外相
        return "minister"
    if JUNIOR.search(title):
        # 兼職（Minister of State and Minister for Foreign Affairs など）は、閣僚などに入れる。「首相の特別代表」のような、他人の職への言及は入れない
        rest = JUNIOR.sub(" ", title)
        if re.search(r"(?:^|\band\b|,|&)\s*(?:the\s+)?(?:Prime Minister|Minister (?:for|of)\b|Foreign Minister|President of (?!the (?:Security )?Council)|Vice[- ]President)", rest, re.I):
            return "minister"
        return "junior"
    if DIPLOMAT.search(title):
        return "diplomat"
    if CORE.search(title) and not re.match(r"\s*(?:the )?[Rr]epresentative", title):
        return "minister"
    if REP.search(title):
        return "rep"
    return "unknown"


def chair_role(text):
    """名乗りだけで決める（representative とだけ名乗る場合は外交官に数える。以前の定義との比較のために残す）。"""
    r = chair_role_detail(text)
    return "diplomat" if r == "rep" else r


_PR = re.compile(r"Permanent Representative|Ambassador|Charg|Deputy Permanent|Alternate", re.I)


def chair_role_combined(text, index_gov, index_rep, index_name, index_position="", meeting_num=None):
    """名乗り＋索引。-> (区分, 根拠)

    名乗りに位の語があれば、名乗りで決める（索引の印の付け漏れが確かめられているため）。
    representative とだけ名乗る、または in my national capacity のときは、索引で決める：
      索引の印が閣僚など → minister、索引の役職が常駐代表など、または外交官の印 → diplomat。
      1つの行に複数の人がまとめてあるとき（氏名に「/」）：全員が外交官の印なら diplomat、閣僚などの印が混じるなら unknown。
      主宰の印の付け漏れを本文で確かめた会合（chair_fixes）では、索引の印を信用しない：1人の行ならその区分、まとめた行なら unknown。"""
    r = chair_role_detail(text)
    if r == "junior" and re.search(r"\bMinister of State\b", _title(text) or "", re.I):
        # Minister of State は、国によって閣僚（UAE など）。名乗りだけでは決まらない
        if meeting_num in CORE_ALL:                      # 名簿で閣僚と確かめた会合
            return "minister", "印の付け漏れの直し"
        if index_gov == "1" and index_rep != "1" and "/" not in (index_name or ""):      # 索引の印が閣僚など（1人の行）
            return "minister", "名乗りと索引の印"
    if r in ("", "minister", "junior", "diplomat"):
        return r, "名乗り"
    return chair_role_index(index_gov, index_rep, index_name, index_position, meeting_num)


def chair_role_index(index_gov, index_rep, index_name, index_position="", meeting_num=None):
    """索引だけで決める（名乗りがない発言用）。-> (区分, 根拠)"""
    multi = "/" in (index_name or "")
    if meeting_num in GOV_WRONG and not multi:           # 閣僚でない主宰者に、閣僚などの印が付いている会合
        return "junior", "印の付きすぎの直し"
    if meeting_num in CORE_ALL and index_gov != "1" and (multi or not _PR.search(index_position or "")):
        return ("unknown", "索引が複数人") if multi else ("minister", "印の付け漏れの直し")
    if meeting_num in JUNIOR_ALL and index_gov != "1" and multi:
        return "unknown", "索引が複数人"
    if meeting_num in JUNIOR_ALL and index_gov != "1" and not _PR.search(index_position or ""):
        return "junior", "印の付け漏れの直し"
    if multi:
        # まとめた行。全員が外交官の印なら外交官。閣僚などの印が混じるなら、だれの発言か分からない
        return ("diplomat", "索引の印（複数人、外交官だけ）") if (index_gov != "1" and index_rep == "1") else ("unknown", "索引が複数人")
    if index_gov == "1":
        return "minister", "索引の印"
    if index_rep == "1" or _PR.search(index_position or ""):
        return "diplomat", "索引の印"
    return "unknown", "索引に印なし"
