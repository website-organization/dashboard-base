from pathlib import Path

map_implementation_instructions = Path(__file__).with_name("website_rules").joinpath("gemeinsame/google-maps.md").read_text()
