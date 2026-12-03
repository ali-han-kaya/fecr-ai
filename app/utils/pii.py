"""D4: PII validasyonu — requester_ref için 3 net regex.

Bu fonksiyon şemada ve route'da kullanılır. Testler bu pattern'lerin her biri
için en az 1 pozitif + 1 negatif örnek içermeli.

Pattern'ler:
1. E-posta: RFC 5322 basitleştirilmiş
2. Alman telefonu: +49 veya 0 prefix, 6+ rakam
3. İsim: "Herr/Frau X Y" veya "X Y" (büyük harf + küçük harf + boşluk + büyük harf + küçük harf)
"""
import re
from typing import Final


# Pattern'ler (büyük/küçük harf duyarsız değil — Türkçe/ Almanca isimler için)
EMAIL_PATTERN: Final[re.Pattern] = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)
PHONE_DE_PATTERN: Final[re.Pattern] = re.compile(
    r"(\+49|0)\s?[1-9][0-9 \-]{6,}"
)
NAME_PATTERN_TITLED: Final[re.Pattern] = re.compile(
    r"(Herr|Frau)\s+[A-ZÄÖÜ][a-zäöüß]+\s+[A-ZÄÖÜ][a-zäöüß]+"
)
NAME_PATTERN_SIMPLE: Final[re.Pattern] = re.compile(
    r"\b[A-ZÄÖÜ][a-zäöüß]{2,}\s+[A-ZÄÖÜ][a-zäöüß]{2,}\b"
)

# Birleşik: bunlardan biri eşleşirse PII var
PII_PATTERNS: Final[list[re.Pattern]] = [
    EMAIL_PATTERN,
    PHONE_DE_PATTERN,
    NAME_PATTERN_TITLED,
    NAME_PATTERN_SIMPLE,
]


def contains_pii(value: str) -> tuple[bool, str | None]:
    """Verilen string'te PII var mı?

    Returns:
        (False, None) — PII yok
        (True, "EMAIL_PATTERN") — PII var, hangi pattern eşleşti

    ULTRA: İsim pattern'i çok geniş — BER-TAFEL gibi kurum kodlarını false positive
    etmemek için 2 kelime ve her kelime >=3 harf şartı zaten var. Yine de
    kurum içi kodlar için izin listesi: BER-, TAFEL-, REQ- içerenler PII değildir.
    """
    if not value:
        return False, None
    # ULTRA allowlist — kurum içi kodlar
    allow_prefixes = ("BER-", "TAFEL-", "REQ-", "FECR-")
    if any(value.startswith(p) or f"-{p}" in value for p in allow_prefixes):
        # yine de email/telefon varsa yakala, sadece isim pattern'ini es geç
        for p in (EMAIL_PATTERN, PHONE_DE_PATTERN):
            if p.search(value):
                return True, p.pattern
        # isim pattern'leri allowlist için skip — kurum kodu ise PII değil
        if any(c.isdigit() or c == "-" for c in value):
            # içinde rakam/tire varsa kurum kodu olasılığı yüksek → isim PII sayma
            # ama Herr/Frau titularını yine yakala
            if NAME_PATTERN_TITLED.search(value):
                return True, NAME_PATTERN_TITLED.pattern
            return False, None
    for p in PII_PATTERNS:
        if p.search(value):
            return True, p.pattern
    return False, None
