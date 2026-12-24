"""Builds example/ by really running the command line. Every number and answer is invented."""
import os
import shutil
import sys
import tempfile

from play import Run, answer, g, kill, none, to_parts

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "example")


def go(d):
    r = Run(d)
    to_parts(r, ["Do viewers watch short videos at night?",
                 "Which hour of the night brings the most saves?",
                 "Does the caption language change saves?",
                 "Do small accounts lose saves at night?",
                 "Why do large accounts avoid posting at night?",
                 "Does uploading a video twice raise saves?"],
             {"Q3": [("some hours of the night bring saves", "holds")],
              "Q6": [("large accounts avoid posting at night", "holds")]},
             [("large accounts", "accounts with over 100,000 followers"),
              ("small accounts", "accounts with under 10,000 followers")],
             "Example on invented data. None of these findings are real.")
    r.file("pairs", {"from": "Q2", "to": {"Q3": {"rel": "needed_by", "why": "without night "
                     "viewers there is no best hour to find"}}})
    answer(r, "Q2", "Viewers watch short videos at night, but no single hour stands out: "
           "saves were spread evenly from 22:00 to 04:00 in this invented sample.")
    r.file("effects", {"from": "Q2", "to": {"Q3": dict(kill(
        "irrelevant", "saves were spread evenly from 22:00 to 04:00", "Which hour of the night",
        "with saves spread evenly there is no best hour left to look for"),
        still_matters_if="the spread hid a peak within one country")}})
    none(r, "Q2")
    answer(r, "Q5", "Large accounts posted at night as often as by day, and small accounts "
           "kept their saves.")
    r.file("effects", {"from": "Q5", "to": {"Q6": dict(kill(
        "nonsensical", "Large accounts posted at night as often as by day",
        "large accounts avoid posting at night",
        "it asks why something happens that did not happen"),
        still_matters_if="the largest accounts were missing from the sample")}})
    none(r, "Q5")
    answer(r, "Q4", "A reposted video in a second language gained saves, and the repost "
           "itself explains most of the gain.")
    r.file("effects", {"from": "Q4", "to": {"Q7": {"rel": "reframes", "because":
        "the repost itself explains most of the gain", "hits": "uploading a video twice",
        "why": "a second upload in another language is not the same video"}}})
    none(r, "Q4")
    return r


if __name__ == "__main__":
    d = tempfile.mkdtemp()
    r = go(d)
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    for f in ("matrix.html", "state.json"):
        shutil.copy(os.path.join(r.path, f), OUT)
    print(r("next"))
    print(r("status"))
