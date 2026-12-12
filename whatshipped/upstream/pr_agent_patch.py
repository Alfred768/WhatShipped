"""Selected MIT-licensed functions from The-PR-Agent/pr-agent c5af43a14fc9830574e37edce3b7a85a31d68555.
See pr-agent.LICENSE and THIRD_PARTY.md. Standalone variant omits the service
logger and accepts a string for the optional deleted-file flag.
"""
import json
import re
from itertools import chain

## Unified diff headers, as parsed by PR-Agent.
RE_HUNK_HEADER = re.compile(
    r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[ ]?(.*)")
NO_NEWLINE_AT_EOF_MARKER = r'\ No newline at end of file'
_SPLITLINES_BREAK_CHARS = "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"


def split_diff_lines(text: str) -> list[str]:
    """Split on line feeds only, as git does; ``str.splitlines()`` also breaks on U+2028, form feeds, etc."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [line.removesuffix("\r") for line in lines]


def quote_diff_filename(filename: str) -> str:
    """Render printable paths verbatim and non-printable paths as JSON strings."""
    # The single-quoted form is an opaque label, not a Python string literal.
    # Keep it unchanged for printable paths, including quotes and backslashes.
    if filename.isprintable():
        return f"'{filename}'"
    # A distinct delimiter separates escaped labels from literal printable paths.
    encoded = json.dumps(filename, ensure_ascii=False)
    return "".join(char if char.isprintable() else json.dumps(char)[1:-1] for char in encoded)


def count_patch_lines(patch: str) -> tuple[int, int]:
    """Count added and removed lines using Git's LF-delimited patch lines."""
    return patch.count("\n+") + patch.startswith("+"), patch.count("\n-") + patch.startswith("-")


def to_hunk_only_patch(patch_str: str) -> str:
    """Drop unified-diff file metadata before the first hunk.

    ``FilePatchInfo.patch`` consumers expect hunk-only patches and may otherwise
    treat ``---``/``+++`` file headers as changed source lines. Returns an empty
    string when the diff has no textual hunk, for example a rename-only change.
    """
    hunk_start = patch_str.find("@@")
    while hunk_start != -1:
        if hunk_start == 0 or patch_str[hunk_start - 1] in _SPLITLINES_BREAK_CHARS:
            return patch_str[hunk_start:]
        hunk_start = patch_str.find("@@", hunk_start + 2)
    return ""

def extract_hunk_headers(match):
    res = list(match.groups())
    start1 = int(res[0]) if res[0] is not None else 0
    size1 = int(res[1]) if res[1] is not None else 1
    start2 = int(res[2]) if res[2] is not None else 0
    size2 = int(res[3]) if res[3] is not None else 1
    section_header = res[4] if res[4] is not None else ""
    return section_header, size1, size2, start1, start2

def decouple_and_convert_to_hunks_with_lines_numbers(patch: str, file) -> str:
    """
    Convert a given patch string into a string with line numbers for each hunk, indicating the new and old content of
    the file.

    Args:
        patch (str): The patch string to be converted.
        file: An object containing the filename of the file being patched.

    Returns:
        str: A string with line numbers for each hunk, indicating the new and old content of the file.

    example output:
## src/file.ts
__new hunk__
881        line1
882        line2
883        line3
887 +      line4
888 +      line5
889        line6
890        line7
...
__old hunk__
        line1
        line2
-       line3
-       line4
        line5
        line6
           ...
    """

    # Add a header for the file
    if file:
        # if the file was deleted, return a message indicating that the file was deleted
        if getattr(file, 'edit_type', None) == 'deleted':
            return f"\n\n## File {quote_diff_filename(file.filename)} was deleted\n"

        patch_with_lines_str = f"\n\n## File: {quote_diff_filename(file.filename)}\n"
    else:
        patch_with_lines_str = ""

    rendered_hunks = [patch_with_lines_str]
    patch_lines = split_diff_lines(patch)
    new_content_lines = []
    old_content_lines = []
    header_line = None
    start2 = 0
    skip_hunk = False
    # Finish the last hunk through the same path as a hunk followed by another header.
    for line_i, line in enumerate(chain(patch_lines, (None,))):
        if line == NO_NEWLINE_AT_EOF_MARKER:
            continue

        if line is None or line.startswith('@@'):
            if line is not None:
                hunk_header_match = RE_HUNK_HEADER.match(line)
                if not hunk_header_match:
                    skip_hunk = True
                    continue
            if header_line is not None and (new_content_lines or old_content_lines):
                patch_with_lines_str = f'\n{header_line}\n'
                is_plus_lines = any(line.startswith('+') for line in new_content_lines)
                is_minus_lines = any(line.startswith('-') for line in old_content_lines)
                # Always present the new hunk for the section, otherwise the LLM gets confused
                if is_plus_lines or is_minus_lines:
                    patch_with_lines_str = patch_with_lines_str.rstrip('\r\n') + '\n__new hunk__\n'
                    for i, line_new in enumerate(new_content_lines):
                        patch_with_lines_str += f"{start2 + i} {line_new}\n"
                if is_minus_lines:
                    patch_with_lines_str = patch_with_lines_str.rstrip('\r\n') + '\n__old hunk__\n'
                    for line_old in old_content_lines:
                        patch_with_lines_str += f"{line_old}\n"
                # Keep completed hunks out of subsequent rstrip/concatenation work.
                rendered_hunks.append(patch_with_lines_str)
            if line is None:
                break
            skip_hunk = False
            header_line = line
            _, _, _, _, start2 = extract_hunk_headers(hunk_header_match)
            new_content_lines = []
            old_content_lines = []

        elif skip_hunk:
            continue
        elif header_line is None:
            # Ignore unified-diff file metadata before the first valid hunk.
            continue
        elif line.startswith('+'):
            new_content_lines.append(line)
        elif line.startswith('-'):
            old_content_lines.append(line)
        else:
            if not line and line_i: # if this line is empty and the next line is a hunk header, skip it
                if line_i + 1 < len(patch_lines) and patch_lines[line_i + 1].startswith('@@'):
                    continue
                elif line_i + 1 == len(patch_lines):
                    continue
            new_content_lines.append(line)
            old_content_lines.append(line)

    return "".join(rendered_hunks).rstrip("\r\n")
