"""Removes secrets from the text of errors and log entries. Call it before the text is saved."""
import re
from urllib.parse import quote

# The access tokens of GitHub and of the model have known beginnings. The token of the GitHub App changes every hour,
# so a text can hold one that the caller does not know.
KNOWN_TOKENS = r"\b(?:gh[a-z]_|github_pat_|sk-ant-)(?a:[\w.-]*\w)"


def mask_secrets(text: str, *secrets: str | None) -> str:
    """`text` with `***` in the place of each secret, and of each token that looks like one of GitHub or of the model.

    The usual call is `mask_secrets(error, *settings.secrets, github_token)`. Empty secrets are ignored.
    """
    values = {form for secret in secrets if secret for form in (secret, quote(secret, safe=""))}  # as it is and in a URL
    longest_first = sorted(values, key=len, reverse=True)  # a secret can be a part of another one
    return re.sub("|".join([*map(re.escape, longest_first), KNOWN_TOKENS]), "***", text)
