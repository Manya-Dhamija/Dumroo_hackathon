"""The prompt asks only about what the prescription mentions."""
from teachback.model import explain_prompt


def test_the_prompt_names_the_unit_and_the_food_word():
    prompt = explain_prompt("Syrup Alex 5 ml 2 times a day after food for 5 days.")
    assert "then 30 minutes before food" in explain_prompt("Take 1 tablet once a day 30 minutes before food.")
    assert "how many ml to take" in prompt and "then after food" in prompt and "tablets" not in prompt


def test_the_prompt_offers_every_choice_when_the_note_is_not_plain():
    prompt = explain_prompt("Take 2 daily.")
    assert "tablets, capsules, ml or drops" in prompt and "before or after food" in prompt
