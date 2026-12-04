"""Phase 4 check that runs WITHOUT an API key (the LLM is replaced by a fake).

Run:  py tests/test_chatbot_offline.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import chatbot  # noqa: E402

calls = []


def fake_llm(system, user):
    calls.append((system, user))
    return "FAKE ANSWER"


chatbot.call_llm = fake_llm          # swap the real LLM for the fake one
ok = True


def check(name, condition):
    global ok
    ok &= condition
    print(f"  [{'PASS' if condition else 'FAIL'}] {name}")


print("Grounded mode, in-graph question:")
r = chatbot.answer("What happens if the pressure gets too high?", use_graph=True)
system, user = calls[-1]
check("retrieved the high-pressure deviation", "DEV:reactor_r0301|pressure|more" in r["retrieved_ids"])
check("graph text (SV-301) is inside the prompt", "SV-301" in user)
check("prompt tells the model to use only the given knowledge", "ONLY" in system)
check("returns the model's reply", r["answer"] == "FAKE ANSWER")

print("Grounded mode, off-topic question:")
n = len(calls)
r = chatbot.answer("What happens if the agitator motor fails?", use_graph=True)
check("answers 'not covered'", r["answer"] == chatbot.NOT_COVERED)
check("did not call the LLM", len(calls) == n)

print("Baseline mode:")
r = chatbot.answer("What happens if the pressure gets too high?", use_graph=False)
system, user = calls[-1]
check("no graph text in the prompt", "SV-301" not in user and r["context"] == "")
check("same reactor description as grounded mode", chatbot.REACTOR in system)

print("\nPHASE 4 WIRING OK" if ok else "\nSomething is wrong - see FAIL lines above")
sys.exit(0 if ok else 1)