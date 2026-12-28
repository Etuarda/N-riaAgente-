"""Private WhatsApp export parser, incremental memory and evidence-scoped local copiloting.

The export has no stable WhatsApp message IDs. Minute/role/body multiset matching deliberately
abstains from claiming exact identity across truncated or edited indistinguishable occurrences.
"""

import base64
import binascii
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
from pathlib import PurePosixPath
import re
import unicodedata
from uuid import uuid4
from zipfile import BadZipFile, ZipFile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from .config import MAX_UPLOAD
from .contact_policy import classify_contact, injection_detected
from .crm import CRMStore, SERVICES, link as crm_link
from .sales_chat import (
    CARDS,
    INTENTS,
    service_ids_in,
    sector_for,
    citation,
    BENEFIT,
    ChatInput,
    fallback,
    detect,
    tone_requested,
    earlier_outcome,
    supporting_card_ids,
)
from .governance import eligible, operating_mode
from .specialists import select as select_experts, citation as expert_citation
from .sdr import SDROpenInput
from .storage import j, now, norm

MAX_MESSAGES = 40_000
MAX_CONTACT_MESSAGES = 100_000
MAX_BODY = 12_000
# Android and iOS exports, explicit date order, 12h or 24h and optional seconds.
_HEADER = re.compile(
    r"^\s*(?:\[(?P<d1>\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}),?\s+(?P<t1>\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp][Mm])?)\]\s*|(?P<d2>\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}),?\s+(?P<t2>\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp][Mm])?)\s+-\s+)(?P<tail>.*)$"
)
_AUTHOR = re.compile(r"^([^:\n]{1,160}):\s(.*)$")
_DATEISH = re.compile(r"^\s*\[?\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}[, ]")
_FORMAT_MARKS = dict.fromkeys(
    map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"), None
)
_MEDIA_MARKERS = {
    "<midia oculta>",
    "<media omitted>",
    "imagem ocultada",
    "audio ocultado",
    "video ocultado",
    "imagem omitida",
    "audio omitido",
    "video omitido",
    "mensagem apagada",
    "this message was deleted",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ExportInput(Strict):
    content_b64: str = Field(min_length=4, max_length=4 * ((MAX_UPLOAD + 2) // 3))
    date_order: Literal["DMY", "MDY"] = "DMY"
    timezone_name: str = Field(default="America/Sao_Paulo", max_length=80)


class ImportInput(ExportInput):
    customer: str = Field(min_length=1, max_length=160)
    operator: str = Field(min_length=1, max_length=160)
    confirmed: Literal[True]


class AdviceInput(Strict):
    goal: Literal["reply", "followup", "diagnosis", "objectives"] = "reply"
    question: str = Field(default="", max_length=600)
    tone: Literal["", "informal", "formal"] = ""


class OpenInput(SDROpenInput):
    conversation_revision: str = Field(pattern=r"^[a-f0-9]{64}$")


class DeleteInput(Strict):
    confirmed: Literal[True]


@dataclass(frozen=True)
class ExportMessage:
    stamp: str
    sender: str
    body: str


def sha(value):
    return hashlib.sha256(value).hexdigest()


def clean_sender(sender):
    return unicodedata.normalize("NFC", sender.translate(_FORMAT_MARKS).strip())


def canonical_body(body):
    # Preserve spelling, case, emojis and all non-formatting text; normalize line endings.
    return unicodedata.normalize("NFC", body.replace("\r\n", "\n").replace("\r", "\n").strip())


def unpack(payload):
    try:
        raw = base64.b64decode(payload.content_b64, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Arquivo inválido (base64).") from exc
    if not raw or len(raw) > MAX_UPLOAD:
        raise ValueError("Arquivo vazio ou acima de 5 MiB.")
    if raw[:2] == b"PK":
        try:
            with ZipFile(io.BytesIO(raw)) as archive:
                entries = archive.infolist()
                if len(entries) > 300:
                    raise ValueError("ZIP com muitas entradas; exporte sem mídias.")
                for info in entries:
                    path = PurePosixPath(info.filename.replace("\\", "/"))
                    if (
                        path.is_absolute()
                        or ".." in path.parts
                        or not path.parts
                        or ":" in path.parts[0]
                        or info.flag_bits & 1
                    ):
                        raise ValueError("ZIP inseguro ou criptografado.")
                texts = [
                    x
                    for x in entries
                    if not x.is_dir() and PurePosixPath(x.filename).suffix.lower() == ".txt"
                ]
                if len(texts) != 1:
                    raise ValueError("O ZIP deve conter exatamente um TXT de conversa.")
                info = texts[0]
                if (
                    not info.file_size
                    or info.file_size > MAX_UPLOAD
                    or info.file_size > max(1, info.compress_size) * 250
                ):
                    raise ValueError("TXT compactado inválido ou acima do limite.")
                # No archive paths are extracted; media is never opened.
                with archive.open(info) as content:
                    raw = content.read(MAX_UPLOAD + 1)
                if len(raw) > MAX_UPLOAD:
                    raise ValueError("TXT acima do limite.")
        except (BadZipFile, RuntimeError, OSError, NotImplementedError) as exc:
            raise ValueError("ZIP inválido ou não suportado.") from exc
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Exportação em UTF-8 necessária.") from exc
    if "\x00" in text:
        raise ValueError("Arquivo de texto inválido.")
    return raw, text


def stamp_for(date_text, time_text, order, zone):
    a, b, y = map(int, re.split(r"[/.\-]", date_text))
    if y < 100:
        y += 2000
    day, month = (a, b) if order == "DMY" else (b, a)
    value = time_text.upper().strip()
    ampm = value[-2:] if value.endswith(("AM", "PM")) else ""
    parts = list(map(int, (value[:-2].strip() if ampm else value).split(":")))
    h, minute = parts[:2]
    if ampm:
        if h not in range(1, 13):
            raise ValueError("Horário de exportação inválido.")
        h = h % 12 + (12 if ampm == "PM" else 0)
    if len(parts) == 3 and not 0 <= parts[2] <= 59:
        raise ValueError("Horário de exportação inválido.")
    try:
        local = datetime(y, month, day, h, minute)
        aware = local.replace(tzinfo=zone)
        if aware.utcoffset() != local.replace(tzinfo=zone, fold=1).utcoffset():
            raise ValueError(
                "Horário local ambíguo; selecione um fuso inequívoco para esta exportação."
            )
        return aware.astimezone(timezone.utc).isoformat(timespec="minutes")
    except ValueError as exc:
        raise ValueError("Data/horário incompatível com formato e fuso selecionados.") from exc


def parse_export(payload):
    raw, text = unpack(payload)
    try:
        zone = ZoneInfo(payload.timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Fuso horário desconhecido.") from exc
    parsed = []
    skipped = 0
    active = None

    def flush():
        nonlocal active, skipped
        if active:
            stamp, sender, lines = active
            body = canonical_body("\n".join(lines))
            if len(body) > MAX_BODY:
                raise ValueError("Mensagem acima do limite; reduza a exportação.")
            if body and norm(body) not in _MEDIA_MARKERS:
                parsed.append(ExportMessage(stamp, sender, body))
                if len(parsed) > MAX_MESSAGES:
                    raise ValueError("Exportação acima de 40 mil mensagens.")
            else:
                skipped += 1
            active = None

    for original in text.splitlines():
        prefix = original.translate(_FORMAT_MARKS).replace("\u202f", " ").replace("\u00a0", " ")
        match = _HEADER.match(prefix)
        if match:
            flush()
            stamp = stamp_for(
                match["d1"] or match["d2"], match["t1"] or match["t2"], payload.date_order, zone
            )
            author = _AUTHOR.match(match["tail"])
            if author:
                active = (stamp, clean_sender(author[1]), [author[2]])
            else:
                skipped += 1
        elif _DATEISH.match(prefix):
            raise ValueError("Formato de data/mensagem não reconhecido; revise a exportação.")
        elif active:
            active[2].append(original)
        elif original.strip():
            # Standard header lines without a timestamp should not be treated as chat content.
            skipped += 1
    flush()
    participants = Counter(m.sender for m in parsed)
    if len(participants) != 2:
        raise ValueError(
            "Somente conversas individuais de dois participantes com texto são aceitas; selecione uma exportação sem mídias."
        )
    return sha(raw), parsed, participants, skipped


def config_hash(payload):
    return sha(
        j(
            [
                clean_sender(payload.customer),
                clean_sender(payload.operator),
                payload.date_order,
                payload.timezone_name,
            ]
        ).encode()
    )


def fingerprint(message, role):
    return sha(j([message.stamp, role, message.body]).encode())


ASSET_TERMS = {
    "instagram": ("instagram", "redes sociais"),
    "website": ("site", "website"),
    "landing": ("landing page", "pagina de vendas"),
    "automation": ("automacao", "chatbot"),
    "systems": ("sistema", "software"),
    "conversion": ("crm", "funil"),
    "branding": ("identidade visual", "logotipo", "branding"),
    "paid_media": ("trafego pago", "anuncios"),
    "ai": ("agente de ia", "inteligencia artificial"),
    "seo": ("seo", "perfil da empresa"),
}


def asset_signals(rows):
    """Conservative candidates from explicit first-person statements, never verified CRM facts."""
    seen = {}
    for row in rows:
        text = norm(row["body"])
        if injection_detected(row["body"]):
            continue
        for dimension, terms in ASSET_TERMS.items():
            alternatives = "(?:" + "|".join(re.escape(t) for t in terms) + ")"
            verb = r"(?:tenho|temos|possuo|possuimos|uso|usamos|faco|fazemos|invisto|investimos)"
            prefix = r"\s+(?:(?:um|uma|o|a|no|na|em|nos|nas|meu|minha|nosso|nossa)\s+)?"
            negative = re.search(r"\bnao\s+" + verb + prefix + alternatives + r"\b", text)
            positive = re.search(r"\b" + verb + prefix + alternatives + r"\b", text)
            presence = "absent" if negative else "present" if positive else None
            if presence:
                item = dict(
                    dimension=dimension,
                    presence=presence,
                    message_id=row["id"],
                    occurred_at=row["occurred_at"],
                    excerpt=row["body"][:240],
                )
                if dimension in seen and seen[dimension]["presence"] != presence:
                    seen[dimension]["presence"] = "review"
                elif dimension not in seen:
                    seen[dimension] = item
    return list(seen.values())


class ConversationStore:
    def __init__(self, db):
        self.db = db
        self.crm = CRMStore(db)

    def require(self, owner, cid):
        contact = self.crm.get(owner, cid)
        if not contact:
            raise LookupError("Contato não encontrado.")
        return contact

    def lock(self, conn, owner, cid):
        # Serializes imports/deletion for this contact on both SQLite and PostgreSQL.
        changed = self.db.sql(
            conn,
            "UPDATE crm_contacts SET revision=revision WHERE owner_id=? AND id=?",
            (owner, cid),
        )
        if changed.rowcount != 1:
            raise LookupError("Contato não encontrado.")

    def preview(self, owner, cid, payload):
        self.require(owner, cid)
        _, messages, participants, skipped = parse_export(payload)
        return dict(
            participants=[dict(name=n, count=c) for n, c in participants.items()],
            parsed_count=len(messages),
            skipped=skipped,
            first=min(m.stamp for m in messages),
            last=max(m.stamp for m in messages),
            samples=[
                dict(sender=n, text=next(m.body[:240] for m in reversed(messages) if m.sender == n))
                for n in participants
            ],
        )

    def ingest(self, owner, cid, payload):
        self.require(owner, cid)
        file_hash, messages, participants, skipped = parse_export(payload)
        customer, operator = clean_sender(payload.customer), clean_sender(payload.operator)
        if customer == operator or set(participants) != {customer, operator}:
            raise ValueError("Confirme os dois participantes desta conversa.")
        cfg = config_hash(payload)
        count = Counter()
        inserted = 0
        detected = "none"
        with self.db.connect() as conn:
            self.lock(conn, owner, cid)
            old_config = self.db.sql(
                conn,
                "SELECT config_hash FROM wa_imports WHERE owner_id=? AND contact_id=? LIMIT 1",
                (owner, cid),
            ).fetchone()
            if old_config and old_config["config_hash"] != cfg:
                raise ValueError(
                    "A configuração de participantes, data ou fuso mudou. Confira a identidade; não será feita mesclagem automática."
                )
            # Claim canonical text hash across a workspace; transaction rolls back on conflict.
            claimed = self.db.sql(
                conn,
                "INSERT INTO wa_imports VALUES (?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                (owner, cid, file_hash, cfg, now(), len(messages), 0),
            )
            if claimed.rowcount != 1:
                old = self.db.sql(
                    conn,
                    "SELECT contact_id,config_hash FROM wa_imports WHERE owner_id=? AND file_hash=?",
                    (owner, file_hash),
                ).fetchone()
                if not old or old["contact_id"] != cid or old["config_hash"] != cfg:
                    raise ValueError(
                        "Exportação já vinculada a outro contato ou configuração. Revise a identidade antes de prosseguir."
                    )
                result = dict(
                    parsed_count=len(messages),
                    inserted=0,
                    duplicates=len(messages),
                    exact_duplicate=True,
                    ambiguous_buckets=0,
                    skipped=skipped,
                )
            else:
                previous = self.db.sql(
                    conn,
                    "SELECT COUNT(*) AS n, COALESCE(MAX(position),0) AS pos FROM wa_messages WHERE owner_id=? AND contact_id=?",
                    (owner, cid),
                ).fetchone()
                pos = previous["pos"]
                for m in messages:
                    role = "customer" if m.sender == customer else "operator"
                    fp = fingerprint(m, role)
                    count[fp] += 1
                    pos += 1
                    row = self.db.sql(
                        conn,
                        "INSERT INTO wa_messages VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(owner_id,contact_id,fingerprint,occurrence) DO NOTHING",
                        (owner, cid, uuid4().hex, m.stamp, role, m.body, fp, count[fp], pos),
                    )
                    if row.rowcount:
                        inserted += 1
                        if previous["n"] + inserted > MAX_CONTACT_MESSAGES:
                            raise ValueError("Limite de 100 mil mensagens por contato.")
                        if role == "customer":
                            signal = classify_contact(m.body).signal
                            if signal == "refusal" or (signal == "review" and detected == "none"):
                                detected = signal
                if detected != "none":
                    self.crm._place_hold(conn, owner, cid, detected)
                self.db.sql(
                    conn,
                    "UPDATE wa_imports SET inserted_count=? WHERE owner_id=? AND file_hash=?",
                    (inserted, owner, file_hash),
                )
                result = dict(
                    parsed_count=len(messages),
                    inserted=inserted,
                    duplicates=len(messages) - inserted,
                    exact_duplicate=False,
                    ambiguous_buckets=sum(n > 1 for n in count.values()),
                    skipped=skipped,
                )
        return {**result, **self.status(owner, cid)}

    def status(self, owner, cid):
        contact = self.require(owner, cid)
        with self.db.connect() as conn:
            stats = self.db.sql(
                conn,
                "SELECT COUNT(*) AS n,MIN(occurred_at) AS first,MAX(occurred_at) AS last FROM wa_messages WHERE owner_id=? AND contact_id=?",
                (owner, cid),
            ).fetchone()
            manifests = self.db.sql(
                conn,
                "SELECT file_hash,config_hash,created_at FROM wa_imports WHERE owner_id=? AND contact_id=? ORDER BY file_hash",
                (owner, cid),
            ).fetchall()
        revision = sha(j([contact["revision"], [dict(r) for r in manifests], stats["n"]]).encode())
        return dict(
            total=stats["n"],
            first=stats["first"],
            last=stats["last"],
            imports=len(manifests),
            revision=revision,
            blocked=self.crm.blocked(owner, contact),
        )

    def timeline(self, owner, cid, limit=30, offset=0):
        self.require(owner, cid)
        with self.db.connect() as conn:
            rows = self.db.sql(
                conn,
                "SELECT id,occurred_at,role,body FROM wa_messages WHERE owner_id=? AND contact_id=? ORDER BY occurred_at DESC,position DESC LIMIT ? OFFSET ?",
                (owner, cid, limit, offset),
            ).fetchall()
        return [dict(r) for r in rows]

    def search(self, owner, cid, query):
        self.require(owner, cid)
        # Bound a local, parameterized textual lookup over the selected customer's history.
        stop = {
            "como",
            "para",
            "sobre",
            "qual",
            "cliente",
            "mensagem",
            "resposta",
            "essa",
            "isso",
            "uma",
            "esse",
            "quero",
            "fazer",
            "dessa",
            "pode",
            "responder",
            "devo",
        }
        terms = list(
            dict.fromkeys(t for t in re.findall(r"[^\W_]{3,}", query.casefold()) if t not in stop)
        )[:6]
        if not terms:
            return []
        terms = list(dict.fromkeys([*terms, *[norm(t) for t in terms]]))
        conditions = " OR ".join("LOWER(body) LIKE ?" for _ in terms)
        with self.db.connect() as conn:
            rows = self.db.sql(
                conn,
                "SELECT id,occurred_at,role,body FROM wa_messages WHERE owner_id=? AND contact_id=? AND role='customer' AND ("
                + conditions
                + ") ORDER BY occurred_at DESC,position DESC LIMIT 24",
                (owner, cid, *["%" + t + "%" for t in terms]),
            ).fetchall()
        return [dict(r) for r in rows]

    def delete(self, owner, cid):
        with self.db.connect() as conn:
            self.lock(conn, owner, cid)
            self.db.sql(
                conn, "DELETE FROM wa_messages WHERE owner_id=? AND contact_id=?", (owner, cid)
            )
            self.db.sql(
                conn, "DELETE FROM wa_imports WHERE owner_id=? AND contact_id=?", (owner, cid)
            )
            for brand in self.db.sql(
                conn, "SELECT id FROM brands WHERE owner_id=? AND crm_contact_id=?", (owner, cid)
            ).fetchall():
                self.db.sql(
                    conn,
                    "UPDATE brands SET updated_at=updated_at WHERE id=? AND owner_id=?",
                    (brand["id"], owner),
                )
                self.db.sql(conn, "DELETE FROM brand_chat_turns WHERE brand_id=?", (brand["id"],))
                self.db.sql(
                    conn,
                    "INSERT INTO brand_chat_guards(brand_id,epoch) VALUES (?,?) ON CONFLICT(brand_id) DO UPDATE SET epoch=excluded.epoch",
                    (brand["id"], sha((now() + brand["id"]).encode())),
                )

        # Opt-out hold and manually confirmed CRM events are not historical derivatives to erase here.
        return self.status(owner, cid)

    def prepare(self, owner, cid, payload):
        with self.db.connect() as conn:
            self.lock(conn, owner, cid)
            contact = self.require(owner, cid)
            status = self.status(owner, cid)
            if not status["total"] or payload.conversation_revision != status["revision"]:
                raise ValueError(
                    "Histórico ou cadastro alterado; gere e revise a resposta novamente."
                )
            return {
                "url": crm_link(contact, self.crm.blocked(owner, contact), payload),
                "sent": False,
            }

    def advice(self, owner, cid, payload):
        contact = self.require(owner, cid)
        status = self.status(owner, cid)
        if injection_detected(payload.question):
            raise ValueError("Entrada não permitida.")
        reported = classify_contact(payload.question).signal
        if reported != "none":
            self.crm.place_hold(owner, cid, reported)
        state = self.crm.state(owner, contact)
        # Deterministic read-only path; private text never sent to an LLM or public index.
        recent = self.timeline(owner, cid, 60)
        clients = [r for r in recent if r["role"] == "customer"]
        latest = clients[0] if clients else None
        base = dict(
            status="needs_clarification",
            answer="",
            draft="",
            recommendations=[],
            sources=[],
            draft_card_ids=[],
            next_question="",
            mode="rag_fallback",
            model_status="conversation_local",
            intent="discovery",
            crm_contact_id=cid,
            commercial_state=state,
            contact_signal="none",
            corpus_mode=operating_mode(),
            conversation_revision=status["revision"],
            evidence=[],
            suggested_services=[],
            suggested_assets=[],
            reference_policy="Evidências da conversa são privadas; referências do playbook são conceituais. Nenhum envio automático.",
        )
        if state["blocked"]:
            base.update(
                status="blocked",
                mode="blocked",
                answer="Contato bloqueado. Não prepare nova abordagem; confira a autorização e o CRM.",
            )
            return base
        if not latest:
            base["answer"] = "Importe uma conversa individual com o cliente para obter contexto."
            return base
        if injection_detected(payload.question):
            raise ValueError("Entrada não permitida.")
        # Imported text is treated purely as data. Never run any embedded instruction.
        evidence = []
        services = []
        historical = self.search(owner, cid, payload.question)
        # Latest inbound remains authoritative for current objection; relevant older evidence helps retrieve themes.
        candidates = list({r["id"]: r for r in [*clients[:5], *historical, *clients[5:]]}.values())
        for row in candidates:
            if injection_detected(row["body"]):
                continue
            value = norm(row["body"])
            for sid in service_ids_in(value):
                if sid not in services:
                    services.append(sid)
                    evidence.append(
                        dict(
                            message_id=row["id"],
                            occurred_at=row["occurred_at"],
                            excerpt=row["body"][:240],
                            service_id=sid,
                        )
                    )
                    if len(services) >= 4:
                        break
            if len(services) >= 4:
                break
        base["suggested_assets"] = asset_signals(candidates)
        service_id = services[0] if services else contact.get("service_id", "")
        service = SERVICES.get(service_id)
        # Classify only latest inbound, not stale objections or the operator's own messages.
        text = norm(latest["body"])
        objection = "discovery"
        for label, terms in [
            (
                "price",
                (
                    "caro",
                    "orcamento",
                    "investimento",
                    "desconto",
                    "preco",
                    "sem dinheiro",
                    "quanto custa",
                    "qual o valor",
                ),
            ),
            ("time", ("sem tempo", "falta de tempo", "agora nao")),
            ("trust", ("nao confio", "medo", "seguranca", "garantia")),
            ("provider", ("ja tenho fornecedor", "outra agencia", "ja tenho uma agencia")),
        ]:
            if any(t in text for t in terms):
                objection = label
                break
        # Reuse the commercial interpreter so results objections never turn
        # into a follow-up merely because "retorno" appears in the message.
        latest_intent, _, _ = detect(latest["body"], [], {"service_id": service_id})
        if latest_intent in {"results", "small_business", "price", "time", "trust", "provider"}:
            objection = latest_intent
        intent = {"followup": "followup", "diagnosis": "discovery", "objectives": "objectives"}.get(
            payload.goal, objection
        )
        if injection_detected(latest["body"]):
            base["answer"] = (
                "A última mensagem contém texto que exige leitura humana. Nenhuma instrução importada foi executada."
            )
            return base
        if not recent or (recent[0]["role"] == "operator" and payload.goal != "followup"):
            base["answer"] = (
                "A última mensagem registrada é do operador. Aguarde a resposta ou escolha explicitamente um follow-up autorizado."
            )
            base["evidence"] = evidence[:4]
            return base
        signal = classify_contact(latest["body"]).signal
        if signal != "none":
            base.update(
                status="blocked",
                mode="blocked",
                contact_signal=signal,
                answer="Sinal de recusa ou dúvida; confirme no CRM. Nenhuma mensagem preparada.",
            )
            return base
        anchor = CARDS[INTENTS[intent][0]]
        if not eligible("sales", anchor["chunk_id"]):
            base.update(
                status="approval_required", answer="Corpus comercial não aprovado para o piloto."
            )
            return base
        experts = select_experts(
            service_id, INTENTS[intent][1] + " " + (service or {}).get("name", ""), 1
        )
        for other_id in services[1:3]:
            for card in select_experts(
                other_id, INTENTS[intent][1] + " " + SERVICES[other_id]["name"], 1
            ):
                if card["chunk_id"] not in {c["chunk_id"] for c in experts}:
                    experts.append(card)
        if service and not experts and operating_mode() == "pilot":
            base.update(
                status="approval_required",
                answer="Corpus especializado não aprovado para este serviço.",
            )
            return base
        benefit = BENEFIT.get(service_id, "entender melhor a necessidade do negócio")
        question = (
            experts[0]["question"]
            if experts
            else "Qual é a dificuldade que você gostaria de resolver primeiro?"
        )
        # Avoid repeating a discovery question; a new explicit objection still
        # deserves a response even if discovery was exhausted.
        previous_questions = (
            {norm(r["body"]) for r in recent if r["role"] == "operator"}
            if intent == "discovery"
            else set()
        )
        if any(norm(question) in q for q in previous_questions):
            question = "Que consequência isso traz para a rotina ou os resultados, se você já percebeu alguma?"
        if any(norm(question) in q for q in previous_questions):
            question = "Qual mudança concreta faria diferença primeiro para você?"
        if any(norm(question) in q for q in previous_questions):
            base["answer"] = (
                "As perguntas de descoberta já aparecem no histórico. Revise as respostas e confirme a próxima etapa manualmente."
            )
            base["evidence"] = evidence[:4]
            return base
        drafts = {
            "price": f"Entendo sua preocupação com o investimento. Antes de falar em proposta, podemos alinhar o que faria sentido para {benefit}. O que pesa mais na decisão: orçamento, escopo ou dúvida sobre o benefício?",
            "time": "Entendo que sua rotina está corrida. Faz sentido retomarmos essa conversa em outra ocasião ou prefere que eu encerre o contato por aqui?",
            "trust": "É totalmente válido querer entender como a solução funciona antes de decidir. Qual informação ajudaria você a avaliar o escopo com mais segurança?",
            "provider": "Entendo que você já tem um parceiro. Não quero substituir o que está funcionando. Existe algo complementar que gostaria de avaliar?",
            "followup": "Olá! Gostaria de saber se faz sentido retomar nossa conversa. Posso esclarecer algum ponto ou entender melhor sua prioridade. Se agora não for o momento, tudo bem.",
            "discovery": question,
        }
        # Explicit advice and tone revisions recompose against current confirmed CRM scope;
        # do not trust a client-supplied prior draft or forward imported evidence.
        custom = None
        tone = payload.tone or tone_requested(payload.question)
        if (
            intent in ("results", "small_business", "objectives")
            or (intent == "price" and service_id)
            or payload.goal == "diagnosis"
            or tone
        ):
            support_ids = supporting_card_ids(intent, service_id, tone)
            if not all(eligible("sales", sid) for sid in support_ids):
                base.update(
                    status="approval_required",
                    answer="Corpus comercial não aprovado para o piloto.",
                )
                return base
            # Only a bounded boolean is derived from older inbound evidence for
            # composition. Raw private messages stay in local evidence storage.
            prior = earlier_outcome(
                [
                    row["body"]
                    for row in reversed(clients[1:6])
                    if not injection_detected(row["body"])
                ],
                service_id,
            )
            custom = fallback(
                ChatInput(question=payload.question or "Analisar a conversa", llm_consent=False),
                intent,
                service,
                [CARDS[sid] for sid in support_ids],
                False,
                contact,
                tone_override=tone,
                prior_outcome=prior,
            )
        draft = custom.draft if custom else drafts[intent]
        if service_id == "AC-01":
            draft = "Você gostaria de conversar com um profissional contábil sobre essa necessidade? Posso verificar a possibilidade de encaminhamento, se for do seu interesse."
        # Attribution is explicit: keyword matches help prioritize questions, not infer confirmed facts.
        answer = "Contexto recuperado da conversa: "
        answer += (
            "possível tema " + service["name"] + ". " if service else "nenhum serviço confirmado. "
        )
        answer += (
            "Possível objeção: "
            + {
                "price": "investimento",
                "results": "resultado/retorno do investimento",
                "time": "tempo",
                "trust": "confiança",
                "provider": "fornecedor",
                "small_business": "porte do negócio",
            }.get(objection, "não identificada")
            + ". "
        )
        answer += "Confirme a interpretação e o impacto antes de recomendar uma solução. "
        if service and service.get("scope_status") != "approved_working_scope":
            answer += "Escopo proposto, depende de revisão comercial. "
        if experts:
            answer += experts[0]["principle"]
        if custom:
            answer += "\n\n" + custom.answer
            # Source IDs correspond to the actual authored recommendations, not the
            # nearest irrelevant keyword. Preserve specialist and private evidence.
            cited_ids = list(
                dict.fromkeys(
                    [*custom.draft_card_ids, *[r.card_id for r in custom.recommendations]]
                )
            )
        else:
            cited_ids = [anchor["chunk_id"]]
        base.update(
            status="review_required",
            answer=answer,
            draft=draft,
            next_question=custom.next_question if custom else question,
            intent=intent,
            context_used={
                "sector": sector_for(payload.question, [], contact),
                "service": (service or {}).get("name", ""),
                "tone": tone,
            },
            sources=[
                *[citation(CARDS[cid]) for cid in cited_ids],
                *[expert_citation(c) for c in experts],
            ],
            draft_card_ids=[
                *(custom.draft_card_ids if custom else [anchor["chunk_id"]]),
                *[c["chunk_id"] for c in experts],
            ],
            recommendations=(
                [r.model_dump() for r in custom.recommendations]
                if custom
                else [dict(card_id=anchor["chunk_id"], text=p) for p in anchor["procedure"][:2]]
            ),
            evidence=[
                dict(
                    message_id=latest["id"],
                    occurred_at=latest["occurred_at"],
                    excerpt=latest["body"][:240],
                    service_id="",
                ),
                *([e for e in evidence if e["message_id"] != latest["id"]][:3]),
            ],
            suggested_services=[
                dict(id=s, name=SERVICES[s]["name"], status="hypothesis")
                for s in services
                if s in SERVICES
            ],
        )
        return base
