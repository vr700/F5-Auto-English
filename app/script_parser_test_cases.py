from __future__ import annotations

try:
    from app.script_parser import ParseNarrationSegments
except ModuleNotFoundError:
    from script_parser import ParseNarrationSegments


def run_tests() -> None:
    case_1 = """
% z-image-turbo_0001 %
Hay lugares que desaparecen...
& \\4. Terror Kick\\Bats Kick.wav &
Uno de esos lugares estaba...
& \\4. Terror Kick\\HitStereo.wav &
% z-image-turbo_0003 %
Durante años todo parecía normal...
"""
    expected_1 = [
        "Hay lugares que desaparecen...",
        "Uno de esos lugares estaba...",
        "Durante años todo parecía normal...",
    ]
    assert ParseNarrationSegments(case_1) == expected_1

    case_2 = """
Narration one.
% image_1 %
& \\sfx\\one.wav &
% image_2 %
Narration two.
"""
    expected_2 = ["Narration one.", "Narration two."]
    assert ParseNarrationSegments(case_2) == expected_2

    case_3 = """

  Single narration block.
  Keep internal paragraphs.

"""
    expected_3 = ["Single narration block.\n  Keep internal paragraphs."]
    assert ParseNarrationSegments(case_3) == expected_3

    case_4 = """
% image_only %
& \\sfx\\only.wav &
"""
    assert ParseNarrationSegments(case_4) == []

    print("script_parser tests: ok")


if __name__ == "__main__":
    run_tests()
