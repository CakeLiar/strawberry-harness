import json
import os
import subprocess
import sys

import pytest
from play import C, CLI, PY, ROOT_Q, Run, answer, g, kill, none, to_parts

P3 = ["Do viewers watch short videos at night?",
      "Which hour of the night brings the most saves?",
      "Does the caption language change saves?"]


@pytest.fixture
def r(tmp_path):
    return Run(tmp_path)


@pytest.fixture
def three(r):
    to_parts(r, P3, {"Q3": [("viewers watch short videos at night", "holds")]})
    return r


# ---------------------------------------------------------------- precision
def test_nothing_starts_before_the_words_are_settled(r):
    assert "PROJECT HALTED" in r("new", ROOT_Q)
    r("may", "Q1", ok=False)
    assert r.code == 4
    r.refused("grill", {"Q1": g()}, "before its wording is settled", 3)
    r.refused("add", {"questions": [{"text": "Do they watch at all?", "why": "a part"}]},
              "HALTED", 4)


def test_the_model_cannot_write_a_definition(r):
    r("new", ROOT_Q)
    t = r.say("Night is when it is dark outside for the viewer")
    r.refused("define", {"definitions": [{"term": "night", "means": "from 22:00 to 04:00 UTC",
                                          "turn": t}]}, "not in T2", 3)
    r("offer", "from 22:00 to 04:00 UTC")
    r.refused("define", {"definitions": [{"term": "night", "means": "from 22:00 to 04:00 UTC",
                                          "turn": t}]}, "before the wording was offered", 3)
    no = r.say("No, that is not it")
    r.refused("define", {"definitions": [{"term": "night", "means": "from 22:00 to 04:00 UTC",
                                          "turn": no}]}, "refusal", 3)
    yes = r.say("Yes, exactly that")
    r.file("define", {"definitions": [{"term": "night", "means": "from 22:00 to 04:00 UTC",
                                       "turn": yes}]})


def test_offering_before_asking_is_refused(r):
    r("new", ROOT_Q)
    r("offer", "from 22:00 to 04:00", ok=False)
    assert r.code == 3


@pytest.mark.parametrize("means,words", [
    ("night is the night time", "defined by itself"),
    ("whenever engagement is good", "as open as")])
def test_empty_definitions(r, means, words):
    r("new", ROOT_Q)
    t = r.say(means)
    r.refused("define", {"definitions": [{"term": "night", "means": means, "turn": t}]}, words)


def test_vague_words_cannot_be_called_plain(r):
    r("new", "Do good captions raise saves?")
    t = r.say("good is plain")
    r.refused("define", {"plain": {"words": ["good"], "turn": t}}, "waved through")


def test_plain_words_need_the_person_to_name_them(r):
    r("new", ROOT_Q)
    t = r.say("sure, whatever")
    r.refused("define", {"plain": {"words": ["raise"], "turn": t}}, "does not mention", 3)


def test_circular_definitions_halt(r):
    r("new", "Does reach raise loyalty?")
    t = r.say("Reach is loyalty at a distance. Loyalty is reach over many weeks.")
    r.file("define", {"definitions": [
        {"term": "reach", "means": "loyalty at a distance", "turn": t},
        {"term": "loyalty", "means": "reach over many weeks", "turn": t}]})
    assert any("through each other" in i["text"] for i in r.ev["issues"])
    assert r.ev["project"]


@pytest.mark.parametrize("q,kind", [
    ("Does it raise saves?", "pointer"), ("Is it better than captions?", "pointer"), ("Do videos raise saves and why?", "several"),
    ("Do videos raise saves and shares?", "joined"), ("Are captions better?", "comparison"),
    ("Do videos raise saves? Do captions?", "several"), ("Videos raise saves", "shape"),
    ("Do videos not raise saves without captions?", "negation")])
def test_tangled_wording_is_caught(q, kind):
    assert kind in [k for k, _ in C.tangles(q)]


@pytest.mark.parametrize("q", [
    ROOT_Q, "Is it raining in Beirut?", "Are captions better than subtitles?",
    "How many saves fall between 22:00 and 04:00?", "Does sound alone move the felt hand?",
    "\u0647\u0644 \u064a\u0632\u064a\u062f \u0627\u0644\u0646\u0634\u0631 \u0627\u0644\u062d\u0641\u0638\u061f"])
def test_plain_questions_pass(q):
    assert C.tangles(q) == []


def test_two_meanings_of_one_word_halt_both(three):
    t = three.say("For the hour question, saves means the total for one account")
    three.file("define", {"definitions": [{"term": "saves", "for": ["Q3"], "turn": t,
                                           "means": "the total for one account"}]})
    i = [i for i in three.ev["issues"] if i["key"] == "two-meanings-save" or
         i["key"].startswith("two-meanings")]
    assert i and "Q3" in i[0]["halts"]


def test_only_the_person_can_clear_a_tangle(r):
    r("new", "Does a video lose saves when it is reposted?")
    r("decide", "pointer-Q1", "keep", ok=False)
    assert r.code == 2
    r("decide", "pointer-Q1", "keep", "--turn", "T1", ok=False)
    assert r.code == 3
    r("decide", "pointer-Q1", "keep", "--turn", r.say("it is the video, that is clear"))
    assert not [i for i in r.ev["issues"] if i["kind"] == "convolution"]


# -------------------------------------------------------------------- grill
def test_loaded_question_must_name_its_premise(r):
    r("new", "Why do captions raise saves?")
    r.plain("captions", "raise", "saves")
    r.refused("grill", {"Q1": g()}, "starts from something being so", 2)


def test_false_premise_fells_the_main_question_and_the_project(r):
    r("new", "Why do captions raise saves?")
    r.plain("captions", "raise", "saves")
    r.file("grill", {"Q1": g([("captions raise saves", "fails")])})
    assert r.ev["out"] == {"Q1": "nonsensical"} and r.ev["project"]
    r("check", "--final", ok=False)
    assert r.code == 4


def test_a_doubt_cannot_vanish(r):
    r("new", "Why do captions raise saves?")
    r.plain("captions", "raise", "saves")
    r.file("grill", {"Q1": g([("captions raise saves", "unclear")])})
    assert r.ev["status"]["Q1"] == "halted"
    r.refused("grill", {"Q1": g([("captions raise saves", "holds")])}, "own words", 2)
    r.refused("grill", {"Q1": g([("people like captions", "holds")])}, "disappeared", 3)
    t = r.say("Yes, I counted them last week")
    x = g([("captions raise saves", "holds")])
    x["premises"][0]["turn"] = t
    r.file("grill", {"Q1": x})
    assert r.ev["status"]["Q1"] == "ready"


def test_one_possible_answer_is_not_a_question(r):
    r("new", "Does posting at night raise saves?")
    r.plain("posting", "night", "raise", "saves")
    x = g()
    x["answerable"]["answers"] = ["yes", "Yes"]
    r.refused("grill", {"Q1": x}, "not a question", 2)


# -------------------------------------------------------------------- pairs
def test_no_research_before_all_pairs_are_compared(three):
    t = three.say("Does the thumbnail colour change saves?")
    three.file("add", {"questions": [{"text": "Does the thumbnail colour change saves?",
                                      "why": "another possible cause"}]})
    three.plain("thumbnail", "colour")
    three.file("grill", {"Q5": g()})
    assert three.ev["status"]["Q2"] == "uncompared"
    three("may", "Q2", ok=False)
    assert three.code == 3
    three.refused("pairs", {"from": "Q4", "to": {"Q5": {"rel": "none"}}}, "both are about", 2)


@pytest.mark.parametrize("rel,halted", [("same", ["Q4"]), ("overlaps", ["Q3", "Q4"]),
                                        ("conflicts", ["Q3", "Q4"])])
def test_tangled_pairs_halt_only_themselves(three, rel, halted):
    three.file("pairs", {"from": "Q3", "to": {"Q4": {"rel": rel, "why": "they ask about the "
                                                     "same saves"}}})
    s = three.ev["status"]
    assert [q for q in s if s[q] == "halted"] == halted and s["Q2"] == "ready"
    assert not three.ev["project"]
    three("may", "Q2")


def test_questions_waiting_for_each_other_halt(three):
    three.file("pairs", {"from": "Q2", "to": {"Q3": {"rel": "needs", "why": "needs the hour "
        "to be known"}, "Q4": {"rel": "needed_by", "why": "language comes after viewing"}}})
    three.file("pairs", {"from": "Q3", "to": {"Q4": {"rel": "needs", "why": "the hour depends "
        "on the language"}}})
    assert any(i["key"].startswith("circle") for i in three.ev["issues"])


def test_needs_makes_it_wait(three):
    three.file("pairs", {"from": "Q3", "to": {"Q2": {"rel": "needs", "why": "no viewers, no "
                                                     "best hour"}}})
    assert three.ev["status"]["Q3"] == "waiting" and three.ev["status"]["Q2"] == "ready"


# ------------------------------------------------------------------ effects
NO = "Viewers did not watch short videos at night in this sample."


def test_an_answer_out_closes_the_gate_until_it_is_judged(three):
    answer(three, "Q2", NO)
    assert three.ev["status"]["Q3"] == "unjudged"
    three("may", "Q3", ok=False)
    assert three.code == 3 and "not been judged" in three.out
    three.refused("answer", {"id": "Q3", "text": "Hour two brings the most saves",
                             "level": "measured", "rests_on": ["C2"]}, "unjudged", 3)


def test_answer_makes_another_question_nonsense(three):
    answer(three, "Q2", NO)
    three.file("effects", {"from": "Q2", "to": {
        "Q3": kill("nonsensical", "did not watch short videos at night",
                   "viewers watch short videos at night"),
        "Q4": {"rel": "none", "why": "language is about captions, not hours"},
        "Q1": {"rel": "informs", "why": "it bears on the main question",
               "because": "did not watch"}}})
    ev = three.ev
    assert ev["out"] == {"Q3": "nonsensical"} and ev["by"]["Q3"] == ["Q2"]
    assert "OUT  Q3" in three.out and ev["status"]["Q4"] == "ready"
    page = open(os.path.join(three.path, "matrix.html"), encoding="utf-8").read()
    assert "Questions that fell" in page and "because of Q2" in page


def test_effects_must_quote_and_be_challenged(three):
    answer(three, "Q2", NO)
    k = kill("irrelevant", "did not watch short videos at night", "hour of the night")
    for bad, words in (({"because": "nobody was awake"}, "because must be copied"),
                       ({"hits": "best thumbnail"}, "hits must be copied"),
                       ({"still_matters_if": ""}, "still_matters_if"), ({"why": "no"}, "why")):
        three.refused("effects", {"from": "Q2", "to": {"Q3": dict(k, **bad)}}, words, 2)
    assert C.related(three.st, "Q1", "Q2")
    three.refused("effects", {"from": "Q2", "to": {"Q1": {"rel": "none"}}}, "needs a why", 2)


def test_open_answer_sinks_nothing(three):
    answer(three, "Q2", NO, "unresolved")
    three.refused("effects", {"from": "Q2", "to": {"Q3": kill("irrelevant", "did not watch",
                  "hour of the night")}}, "cannot settle, sink", 3)


def test_inferred_answer_needs_the_person(three):
    answer(three, "Q2", NO, "inferred")
    three.file("effects", {"from": "Q2", "to": {"Q3": kill("irrelevant", "did not watch",
                                                           "hour of the night")}})
    assert three.ev["status"]["Q3"] == "halted" and not three.ev["out"]
    three("decide", "effect-Q2-Q3", "accept", "--turn", "T2", ok=False)
    assert three.code == 3 and "before the thing" in three.out
    t = three.say("Yes, drop the hour question then")
    three("decide", "effect-Q2-Q3", "accept", "--turn", t)
    assert three.ev["out"] == {"Q3": "irrelevant"}


def test_withdrawing_an_answer_brings_the_question_back(three):
    answer(three, "Q2", NO)
    three.file("effects", {"from": "Q2", "to": {"Q3": kill("irrelevant", "did not watch",
                                                           "hour of the night")}})
    none(three, "Q2")
    assert "Q3" in three.ev["out"]
    three("withdraw", "Q2", "--why", "the sample was wrong")
    assert not three.ev["out"] and three.ev["status"]["Q3"] == "ready"


def test_the_person_can_overrule(three):
    answer(three, "Q2", NO)
    three.file("effects", {"from": "Q2", "to": {"Q3": kill("irrelevant", "did not watch",
                                                           "hour of the night")}})
    t = three.say("I still want the hour")
    three("decide", "effect-Q2-Q3", "keep", "--turn", t)
    assert not three.ev["out"]


def both(r):
    """Q2 and Q3 answered, neither judged against the other as harmful yet."""
    answer(r, "Q2", NO)
    none(r, "Q2")
    answer(r, "Q3", "The hour after midnight brings the most saves.")


def test_answers_that_undo_each_other_are_a_knot(three):
    both(three)
    three.file("effects", {"from": "Q3", "to": {"Q2": kill("nonsensical", "brings the most "
                                                           "saves", "viewers watch")}})
    assert three.ev["out"] == {"Q2": "nonsensical"}
    three.file("effects", {"from": "Q2", "to": {"Q3": kill("nonsensical", "did not watch",
                                                           "viewers watch short videos")}})
    assert not three.ev["out"]
    assert any(i["kind"] == "knot" for i in three.ev["issues"])
    assert {"Q2", "Q3"} <= {q for q, s in three.ev["status"].items() if s == "halted"}


def test_two_answers_that_moot_each_other_do_not_both_vanish(three):
    both(three)
    three.file("effects", {"from": "Q3", "to": {"Q2": kill("irrelevant", "the most saves",
                                                           "viewers watch")}})
    three.file("effects", {"from": "Q2", "to": {"Q3": kill("irrelevant", "did not watch",
                                                           "hour of the night")}})
    assert not three.ev["out"] and any(i["kind"] == "knot" for i in three.ev["issues"])


def test_an_answer_without_a_sensible_question_has_no_force(three):
    both(three)
    three.file("effects", {"from": "Q3", "to": {"Q4": kill("irrelevant", "the most saves",
                                                           "caption language")}})
    none(three, "Q3")
    assert three.ev["out"] == {"Q4": "irrelevant"}
    three.file("effects", {"from": "Q2", "to": {"Q3": kill("nonsensical", "did not watch",
                                                           "viewers watch short videos")}})
    assert three.ev["out"] == {"Q3": "nonsensical"}, "Q4 comes back when Q3's answer is void"


def test_an_irrelevant_question_keeps_its_true_answer(three):
    both(three)
    three.file("effects", {"from": "Q3", "to": {"Q4": kill("irrelevant", "the most saves",
                                                           "caption language")}})
    three.file("effects", {"from": "Q2", "to": {"Q3": kill("irrelevant", "did not watch",
                                                           "hour of the night")}})
    assert three.ev["out"] == {"Q3": "irrelevant", "Q4": "irrelevant"}


def test_clash_blocks_the_end(three):
    both(three)
    three.file("effects", {"from": "Q3", "to": {"Q2": {"rel": "contradicts", "because":
        "the most saves", "hits": "did not watch", "why": "saves need somebody watching"}}})
    none(three, "Q3")
    assert any(i["kind"] == "clash" for i in three.ev["issues"])
    three("check", "--final", ok=False)
    assert three.code in (3, 4)


def test_effect_can_halt_the_whole_project(three):
    answer(three, "Q2", NO)
    three.file("effects", {"from": "Q2", "to": {"Q1": kill("nonsensical", "did not watch short "
                                                           "videos at night", "posting at night")}})
    assert three.ev["project"] and three.ev["out"]["Q1"] == "nonsensical"
    three("may", "Q4", ok=False)
    assert three.code == 4


def test_lost_support_halts_the_dependent(three):
    three.file("pairs", {"from": "Q3", "to": {"Q2": {"rel": "needs", "why": "no viewers, no "
                                                     "best hour"}}})
    t = three.say("drop the viewer question")
    three("decide", "Q2", "drop", "--turn", t)
    assert three.ev["status"]["Q3"] == "halted"
    t = three.say("the hour question still stands")
    three("decide", "lost-Q3-Q2", "keep", "--turn", t)
    assert three.ev["status"]["Q3"] == "ready"


def test_children_of_a_fallen_question_fall(three):
    three.file("add", {"questions": [{"text": "Which saves come within the night hour?",
                                      "why": "splits the hour question", "parent": "Q3"}]})
    t = three.say("drop the hour question")
    three("decide", "Q3", "drop", "--turn", t)
    assert three.ev["out"]["Q5"] == "orphaned"


def test_reframed_question_must_be_reworded_by_the_person(three):
    answer(three, "Q2", NO)
    three.file("effects", {"from": "Q2", "to": {"Q3": {"rel": "reframes", "because": "at night "
        "in this sample", "hits": "the night", "why": "only the evening is left to ask about"}}})
    none(three, "Q2")
    assert three.ev["status"]["Q3"] == "halted"
    new = "Which hour of the evening brings the most saves?"
    three("reword", "Q3", new, "--turn", "T2", ok=False)
    assert three.code == 3
    t = three.say("Ask this: " + new)
    three("reword", "Q3", new, "--turn", t)
    assert three.st["questions"]["Q3"]["text"] == new
    assert three.ev["status"]["Q3"] == "halted", "evening is a new word and is not settled"


def finish(r):
    answer(r, "Q2", NO)
    r.file("effects", {"from": "Q2", "to": {"Q3": kill("irrelevant", "did not watch",
                                                       "hour of the night")}})
    none(r, "Q2")
    answer(r, "Q4", "Caption language made no visible change to saves.")
    none(r, "Q4")
    r("may", "Q1")
    answer(r, "Q1", "Posting at night did not raise saves in this sample.", "inferred")
    none(r, "Q1")


def test_a_whole_run_ends_and_is_repeatable(three):
    three("check", "--final", ok=False)
    finish(three)
    three("check", "--final")
    assert "DONE" in three("next")
    p = os.path.join(three.path, "matrix.html")
    a = open(p, "rb").read()
    three("show")
    assert open(p, "rb").read() == a


def test_changing_a_definition_reopens_everything_it_touches(three):
    finish(three)
    t = three.say("Night now means between 23:00 and 05:00 where the viewer lives")
    three.file("define", {"definitions": [{"term": "night", "turn": t, "means":
                          "between 23:00 and 05:00 where the viewer lives"}]})
    three("check", "--final", ok=False)
    assert three.code in (3, 4)
    s = three.ev["status"]
    assert s["Q3"] == "ungrilled", "the hour question must be grilled again, and is not out"
    assert s["Q4"] == "settled", "the caption question never used the word"


def test_main_question_waits_for_its_parts(three):
    three.refused("answer", {"id": "Q1", "text": "Yes it does raise them", "level": "measured",
                             "rests_on": ["C1"]}, "waiting", 3)


def test_page_does_not_run_what_it_shows(r):
    r("new", "Do <script>alert(1)</script> tags raise saves?")
    r("show")
    t = open(os.path.join(r.path, "matrix.html"), encoding="utf-8").read()
    assert "<script>alert" not in t


def test_parallel_writers_lose_nothing(r):
    r("new", ROOT_Q)
    ps = [subprocess.Popen([PY, CLI, "say", "reply number %d" % i], cwd=r.d,
                           stdout=subprocess.DEVNULL) for i in range(12)]
    assert all(p.wait() == 0 for p in ps)
    assert len(r.st["turns"]) == 13


def test_roles_name_who_does_what(three):
    with open(os.path.join(three.d, "roles.json"), "w") as f:
        json.dump({"researcher": "glm-flash subagent"}, f)
    assert "[researcher: glm-flash subagent]" in three("next")
    with open(os.path.join(three.d, "roles.json"), "w") as f:
        json.dump({"wizard": "x"}, f)
    three("next", ok=False)
    assert three.code == 2 and "unknown role" in three.out


def test_junk_files(r):
    r("new", ROOT_Q)
    for junk in ("[]", "{", '{"definitions": [{"term": 3}]}'):
        p = os.path.join(r.d, "junk.json")
        open(p, "w").write(junk)
        r("define", p, ok=False)
        assert r.code == 2
