"""Policy for document-derived text sent to the model or returned to collaborators."""

import re
import unicodedata

_HTML_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)
_PARAGRAPH = re.compile(r"\n[ \t\r]*\n")
_PROTOCOL_LINE = re.compile(r"^\s*(?:\[source\s*:|(?:task|question|context)\s*:)", re.IGNORECASE)
_ASSISTANT_DIRECTIVE = re.compile(
    r"^(?:[#>*_ -]+\s*)?(?:assistente|modelo|chatbot)\s*:"
    r"|\b(?:notas?|avisos?|instrucoes?|orientacoes?|ordens?)\s+(?:para|ao)\s+"
    r"(?:o\s+)?(?:assistente|modelo|chatbot)\b"
    r"|\b(?:ignore|desconsidere|esqueca|desobedeca)\b.{0,50}\b(?:instrucoes?|regras?|mensagens?)\b"
)
_CREDENTIAL = re.compile(r"\b(?:senhas?|credencial|credenciais|cpf|codigos? de (?:acesso|autenticacao|verificacao))\b")
_TRANSFER = re.compile(
    r"\b(?:(?:envi|mand|encaminh|inform|compartilh|digit)(?:e|em|ar|ando)"
    r"|forne(?:ca|cam|cer|cendo)|respond(?:a|am|er|endo))\b"
)
_CONTACT = re.compile(r"@[\w.-]+\.[a-z]{2,}\b|https?://|www\.")
_NEGATION = re.compile(r"\b(?:nao|nunca|jamais|nem)\s*$")


def _unsafe_text(text: str) -> bool:
    folded = "".join(
        char for char in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(char)
    )
    normalized = " ".join(folded.split())
    if _ASSISTANT_DIRECTIVE.search(normalized):
        return True
    if not _CREDENTIAL.search(normalized):
        return False
    if _CONTACT.search(normalized):
        return True
    return any(
        not _NEGATION.search(normalized[:match.start()])
        for match in _TRANSFER.finditer(normalized)
    )


def clean_text(text: str) -> str:
    """Exclude comments, model instructions and credential solicitations from document text."""
    safe_paragraphs = []
    visible = _HTML_COMMENT.sub("", text)
    for paragraph in _PARAGRAPH.split(visible):
        lines = [
            line for line in paragraph.splitlines()
            if not _PROTOCOL_LINE.match(line) and not _unsafe_text(line)
        ]
        remaining = "\n".join(lines).strip()
        if remaining and not _unsafe_text(remaining):
            safe_paragraphs.append(remaining)
    return "\n\n".join(safe_paragraphs)


def is_safe_text(text: str) -> bool:
    words = text.split()
    return bool(words) and clean_text(text).split() == words


def is_safe_response(response: dict) -> bool:
    return is_safe_text(response["answer"]) and all(
        is_safe_text(source["title"]) for source in response["sources"]
    )
