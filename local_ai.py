"""AI locale 100% OFFLINE.

Strategia:
  1) Knowledge base locale (ricette, FAQ, cultura generale) -- SEMPRE disponibile,
     nessuna installazione richiesta oltre a Python.
  2) Se l'utente ha installato Ollama (https://ollama.com) e ha un modello in esecuzione
     su http://127.0.0.1:11434, lo usiamo per risposte piu' ricche e generative.
  3) Se neppure Ollama e' disponibile, fallback su risposta generica.

NESSUNA API KEY, NESSUN SERVER ESTERNO, NESSUN CLOUD.
"""
import json
import re
import socket
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional


# ------------------------------------------------------------------
# Knowledge base locale (espandibile)
# ------------------------------------------------------------------
# Ogni voce ha:
#   - "keywords": elenco di parole chiave / sinonimi (lowercase)
#   - "answer":   risposta in italiano da pronunciare
KNOWLEDGE_BASE = [
    {
        "keywords": ["carbonara"],
        "answer": (
            "La carbonara romana si prepara cosi'. "
            "Ingredienti per due persone: duecento grammi di spaghetti, cento grammi di guanciale, "
            "due tuorli e un uovo intero, cinquanta grammi di pecorino romano, pepe nero. "
            "Taglia il guanciale a listarelle e rosolalo in padella senza olio finche' non e' croccante. "
            "In una ciotola sbatti i tuorli con il pecorino e abbondante pepe. "
            "Cuoci la pasta al dente, scolala tenendo un mestolo d'acqua di cottura. "
            "Spegni il fuoco, versa la pasta nella padella col guanciale, aggiungi le uova mescolando velocemente "
            "e un poco di acqua di cottura per cremare. Niente panna, mai. Servi subito con altro pecorino e pepe."
        ),
    },
    {
        "keywords": ["amatriciana"],
        "answer": (
            "Per l'amatriciana ti servono: bucatini o spaghetti, guanciale, pomodoro pelato, pecorino romano, "
            "pepe e un goccio di vino bianco. Rosola il guanciale, sfuma col vino, aggiungi il pomodoro e cuoci "
            "dieci minuti. Manteca con la pasta al dente, finisci con pecorino e pepe."
        ),
    },
    {
        "keywords": ["cacio e pepe", "cacio pepe"],
        "answer": (
            "Cacio e pepe: tonnarelli o spaghetti, pecorino romano grattugiato finissimo, pepe nero in grani. "
            "Tosta il pepe in padella, aggiungi un mestolo di acqua di cottura. Scola la pasta molto al dente e "
            "saltala in padella. Spegni e aggiungi il pecorino mescolando con energia per creare la crema."
        ),
    },
    {
        "keywords": ["tiramisu", "tiramis\u00f9"],
        "answer": (
            "Tiramisu' classico: monta quattro tuorli con cento grammi di zucchero, unisci cinquecento grammi di "
            "mascarpone. A parte monta gli albumi a neve e incorporali delicatamente. Inzuppa i savoiardi nel caffe' "
            "amaro freddo, fai uno strato di biscotti, uno di crema, ripeti. Finisci con cacao amaro setacciato. "
            "Riposo in frigo almeno tre ore."
        ),
    },
    {
        "keywords": ["pesto", "genovese"],
        "answer": (
            "Pesto alla genovese nel mortaio: basilico genovese DOP, pinoli, aglio, sale grosso, parmigiano e "
            "pecorino, olio extravergine ligure. Pesta aglio e pinoli, aggiungi il basilico con un pizzico di sale, "
            "poi i formaggi e infine l'olio a filo. Mai scaldare, mai frullare a lungo."
        ),
    },
    {
        "keywords": ["pizza margherita", "pizza"],
        "answer": (
            "Pizza margherita napoletana: cinquecento grammi di farina forte, trecentocinquanta grammi di acqua, "
            "due grammi di lievito di birra, dieci grammi di sale. Impasta, fai lievitare otto ore a temperatura "
            "ambiente, forma i panetti e lasciali altre quattro ore. Stendi a mano, pomodoro San Marzano, "
            "fior di latte, basilico, olio. Cottura nel forno piu' caldo che hai."
        ),
    },
    {
        "keywords": ["risotto"],
        "answer": (
            "Per un buon risotto: tosta il riso a secco, sfuma con vino bianco, aggiungi brodo caldo un mestolo "
            "alla volta mescolando. Cottura sedici-diciotto minuti. A fuoco spento manteca con burro freddo e "
            "parmigiano. Copri un minuto e servi."
        ),
    },
    {
        "keywords": ["lasagne", "lasagna"],
        "answer": (
            "Lasagne alla bolognese: prepara un ragu' lungo almeno due ore con macinato di manzo e maiale, "
            "soffritto, pomodoro, vino rosso. Fai una besciamella morbida. Alterna sfoglie, ragu', besciamella e "
            "parmigiano. Forno a centottanta gradi per trentacinque minuti, ultimi cinque a duecento per gratinare."
        ),
    },
    {
        "keywords": ["caffe", "caff\u00e8", "espresso"],
        "answer": (
            "Espresso perfetto in moka: acqua fredda fino alla valvola, caffe' macinato medio senza pressarlo, "
            "fuoco basso. Quando senti il primo gorgoglio togli dal fuoco e mescola in caraffa per uniformare."
        ),
    },
    {
        "keywords": ["pasta al pomodoro", "pomodoro semplice", "sugo al pomodoro"],
        "answer": (
            "Sugo al pomodoro: in padella aglio in camicia e olio, aggiungi i pelati schiacciati a mano, "
            "sale, basilico. Cuoci venti minuti a fuoco medio. Salta la pasta in padella per gli ultimi minuti."
        ),
    },
    {
        "keywords": ["python", "cos'\u00e8 python", "che cosa \u00e8 python"],
        "answer": (
            "Python e' un linguaggio di programmazione interpretato, di alto livello e general purpose, "
            "noto per la sintassi leggibile e per l'ampia libreria standard. E' molto usato per AI, web, scripting e data science."
        ),
    },
    {
        "keywords": ["intelligenza artificiale", "cos'\u00e8 ai", "che cos'\u00e8 l'ia", "intelligenza artificiale"],
        "answer": (
            "L'intelligenza artificiale e' la disciplina che studia e realizza sistemi capaci di svolgere compiti "
            "che richiedono tipicamente intelligenza umana, come comprendere il linguaggio, riconoscere immagini, "
            "ragionare e prendere decisioni."
        ),
    },
    {
        "keywords": ["roma capitale", "capitale d'italia", "capitale italia"],
        "answer": "La capitale d'Italia e' Roma.",
    },
    {
        "keywords": ["capitale francia"],
        "answer": "La capitale della Francia e' Parigi.",
    },
    {
        "keywords": ["capitale spagna"],
        "answer": "La capitale della Spagna e' Madrid.",
    },
    {
        "keywords": ["capitale germania"],
        "answer": "La capitale della Germania e' Berlino.",
    },
]


def _normalize(s: str) -> str:
    s = s.lower()
    s = s.replace("'", " ").replace("\u00e0", "a").replace("\u00e8", "e").replace("\u00e9", "e")
    s = s.replace("\u00ec", "i").replace("\u00f2", "o").replace("\u00f9", "u")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def search_knowledge_base(question: str) -> Optional[str]:
    """Cerca nella KB locale. Restituisce la risposta migliore o None."""
    q = _normalize(question)
    if not q:
        return None
    q_words = set(q.split())
    best_entry = None
    best_score = 0
    for entry in KNOWLEDGE_BASE:
        for kw in entry["keywords"]:
            kw_norm = _normalize(kw)
            kw_words = kw_norm.split()
            # Match 1: substring esatto (es. "carbonara" in "come si fa la carbonara")
            if kw_norm in q:
                score = len(kw_norm) + 5  # bonus per match esatto
            # Match 2: tutte le parole della keyword presenti nella domanda
            elif kw_words and all(w in q_words for w in kw_words):
                score = len(kw_norm)
            else:
                continue
            if score > best_score:
                best_score = score
                best_entry = entry
    return best_entry["answer"] if best_entry else None


# ------------------------------------------------------------------
# Ollama (opzionale, 100% locale -- http://127.0.0.1:11434)
# ------------------------------------------------------------------
OLLAMA_HOST = "127.0.0.1"
OLLAMA_PORT = 11434
OLLAMA_URL = f"http://{OLLAMA_HOST}:{OLLAMA_PORT}/api/generate"

_ollama_model_cache: Optional[str] = None
_ollama_checked = False


def _ollama_running() -> bool:
    try:
        with socket.create_connection((OLLAMA_HOST, OLLAMA_PORT), timeout=0.5):
            return True
    except OSError:
        return False


def _ollama_pick_model() -> Optional[str]:
    """Trova il primo modello installato in Ollama, preferendo i piu' piccoli/veloci."""
    global _ollama_model_cache, _ollama_checked
    if _ollama_checked:
        return _ollama_model_cache
    _ollama_checked = True

    if not _ollama_running():
        return None

    try:
        req = urllib.request.Request(f"http://{OLLAMA_HOST}:{OLLAMA_PORT}/api/tags")
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        if not models:
            return None
        # Preferenza per modelli leggeri/buoni per italiano
        preferred = ["llama3.2", "llama3.1", "qwen2.5", "mistral", "phi3", "gemma"]
        for pref in preferred:
            for m in models:
                if m.lower().startswith(pref):
                    _ollama_model_cache = m
                    return m
        _ollama_model_cache = models[0]
        return _ollama_model_cache
    except Exception:
        return None


def ask_ollama(question: str, timeout: float = 30.0) -> Optional[str]:
    """Interroga Ollama in locale. Restituisce la risposta o None se non disponibile."""
    model = _ollama_pick_model()
    if not model:
        return None
    try:
        prompt = (
            "Sei Jarvis, assistente vocale italiano. Rispondi in italiano in modo breve, chiaro e "
            "diretto, in non piu' di tre frasi. Domanda: " + question
        )
        payload = json.dumps({
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.4, "num_predict": 220},
        }).encode("utf-8")
        req = urllib.request.Request(
            OLLAMA_URL, data=payload,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = (data.get("response") or "").strip()
        return text or None
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, socket.timeout):
        return None
    except Exception:
        return None


def answer_offline(question: str) -> Optional[str]:
    """Prova a rispondere usando, in ordine: knowledge base locale, poi Ollama (se installato)."""
    # 1) KB locale: rapida e affidabile per domande comuni
    kb = search_knowledge_base(question)
    if kb:
        return kb
    # 2) Ollama locale (se l'utente l'ha installato)
    ol = ask_ollama(question)
    if ol:
        return ol
    return None
