import re
from typing import Dict, List, Optional

SOUND_EFFECT_TAGS: List[str] = [
    "laugh",
    "chuckle",
    "sigh",
    "groan",
    "exhale",
    "giggle",
    "moan",
    "hmm"
]

ATTITUDE_TAGS: List[str] = [
    "angrily",
    "excited",
    "icy",
    "defensive",
    "grumbling",
    "loudly",
    "softly",
    "fast",
    "sarcastic",
    "happy",
    "disappointed",
    "shy",
    "whispering",
    "smugly",
    "wry",
    "mocking",
    "brash",
    "bitter",
    "ethusiasticly",
    "optimistic",
    "dramatic",
]

class TTSUtils:
    @staticmethod
    def get_sound_effects_tags() -> List[str]:
        return [f"[{tag}]" for tag in SOUND_EFFECT_TAGS]

    @staticmethod
    def get_attitude_tags() -> List[str]:
        return [f"[{tag}]" for tag in ATTITUDE_TAGS]

    @staticmethod
    def get_sound_effects_tags_for_prompt() -> str:
        return " ".join(TTSUtils.get_sound_effects_tags())

    @staticmethod
    def get_attitude_tags_for_prompt() -> str:
        return " ".join(TTSUtils.get_attitude_tags())

    @staticmethod
    def emotions_unify_square_brackets(text: str) -> str:
        """Standardise square-bracket tags in text"""

        # Step 1 ── normalise common parenthetical forms to square brackets so
        # they run through the same pipeline later on.
        specific_sound_map = {
            "laugh": "[laugh]",
            "chuckle": "[chuckle]", 
            "giggle": "[giggle]",
            "groan": "[groan]",
            "sigh": "[sigh]",
            "exhale": "[exhale]"
        }
        
        for sound, replacement in specific_sound_map.items():
            pattern = f"\\({sound}s?\\)"
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

        sound_tags = SOUND_EFFECT_TAGS
        attitude_tags = ATTITUDE_TAGS

        # Step 2-3 ── normalise asterisk and parentheses notations to square brackets
        def normalize_content(match):
            content = match.group(1).strip()
            # Handle plurals by removing trailing 's' if it exists
            if content.endswith('s') and len(content) > 1:
                singular = content[:-1]
                if any(singular.lower() in tag.lower() for tag in sound_tags + attitude_tags):
                    return f"[{singular}]"
            return f"[{content}]"
        
        # Apply to different notation types (order matters - double asterisks first)
        notation_patterns = [
            r"\*\*([^*]+)\*\*",  # Double asterisks
            r"\*([^*]+)\*",      # Single asterisks  
            r"\(([^)]+)\)",      # Parentheses
            r"<([^>]+)>",        # Angle brackets
            r"\{([^}]+)\}"       # Curly braces
        ]
        
        for pattern in notation_patterns:
            text = re.sub(pattern, normalize_content, text)

        def normalise(raw: str) -> str:
            """Lower-case and collapse whitespace/underscores for comparison."""
            return re.sub(r"[ _]+", " ", raw.lower()).strip()

        # Prepare mapping of canonical sound tags by their normalised key for quick lookup
        sound_lookup = {normalise(tag): tag for tag in sound_tags}
        attitude_lookup = {normalise(tag): tag for tag in attitude_tags}

        def replace(match: re.Match) -> str:
            original = match.group(1).strip()
            norm = normalise(original)

            # Exact matches
            if norm in sound_lookup:
                return f"[{sound_lookup[norm]}]"
            if norm in attitude_lookup:
                return f"[{attitude_lookup[norm]}]"

            # Replace pause instructions with ellipsis
            if norm.startswith("pause"):
                return "..."

            # Partial sound‐effect matches (e.g. "evil laughs" → "evil_laugh")
            # Sort by length descending to prioritize more specific matches
            matches = [(key, canonical) for key, canonical in sound_lookup.items() if key in norm]
            if matches:
                # Return the longest match (most specific)
                best_key, best_canonical = max(matches, key=lambda x: len(x[0]))
                return f"[{best_canonical}]"

            # Unknown tag ─ remove it completely
            return ""

        # Run the replacement logic over all square-bracket tags
        text = re.sub(r"\[([^\]]+)\]", replace, text)
        return text

    @staticmethod
    def emotions_replace_with_basic(text: str) -> str:
        """Simplify bracketed sound-effect tags into human-readable vocalisations."""
        
        sound_replacements = {
            'laugh': 'Hah',
            'chuckle': 'Hah', 
            'giggle': 'Hah',
            'exhale': 'ooh...',
            'pause': '...'
        }
        
        notation_patterns = [
            (r'\[', r'\]', r'[^\]]*'),           # Square brackets
            (r'\*\*', r'\*\*', r'[^*]*'),        # Double asterisks  
            (r'\*', r'\*', r'[^*]*'),            # Single asterisks
            (r'\(', r'\)', r'[^)]*'),            # Parentheses
            (r'<', r'>', r'[^>]*'),              # Angle brackets
            (r'\{', r'\}', r'[^}]*')             # Curly braces
        ]
        
        for sound, replacement in sound_replacements.items():
            for open_pat, close_pat, inner_pat in notation_patterns:
                pattern = f"{open_pat}{inner_pat}{sound}s?{inner_pat}{close_pat}"
                text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        # Remove any remaining unhandled tags
        cleanup_patterns = [
            r'\[[^\]]*\]',      # Square brackets
            r'\([^)]*\)',       # Parentheses
            r'<[^>]*>',         # Angle brackets
            r'\{[^}]*\}'        # Curly braces
        ]
        
        for pattern in cleanup_patterns:
            text = re.sub(pattern, "", text)
            
        return text 