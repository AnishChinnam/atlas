import torch, json, random
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from peft import LoraConfig, get_peft_model, TaskType

torch.set_num_threads(4)
torch.manual_seed(42)
random.seed(42)
classes = ["docs", "metrics", "both"]


def dataset(held=False):
    topics = (
        ["checkout", "search", "billing", "inventory"]
        if not held
        else ["catalog", "payments"]
    )
    templates = [
        [
            "explain {} policy",
            "find {} runbook",
            "how does {} recovery work",
            "what are {} rules",
            "describe {} failure threshold",
            "read {} documentation",
        ],
        [
            "count {} errors",
            "show {} statistics",
            "calculate {} failure rate",
            "how many {} requests failed",
            "get {} numbers",
            "report {} totals",
        ],
        [
            "compare {} stats with policy",
            "show {} failures and runbook",
            "check {} numbers against rules",
            "explain {} policy and count errors",
            "give {} documentation plus statistics",
            "get {} totals and thresholds",
        ],
    ]
    if held:
        templates = [
            [
                "summarize {} policy",
                "what does the {} runbook say",
                "describe {} recovery rules",
            ],
            ["compute {} failure rate", "count failed {} requests", "show {} totals"],
            [
                "compare {} errors to policy",
                "list {} statistics and rules",
                "get {} runbook and failure rate",
            ],
        ]
    return [
        (q.format(t), i)
        for i, group in enumerate(templates)
        for q in group
        for t in topics
    ]


def train():
    tok = AutoTokenizer.from_pretrained("models/pythia")
    tok.pad_token = tok.eos_token
    base = AutoModelForSequenceClassification.from_pretrained(
        "models/pythia", num_labels=3, pad_token_id=tok.eos_token_id
    )
    model = get_peft_model(
        base,
        LoraConfig(
            task_type=TaskType.SEQ_CLS,
            r=8,
            lora_alpha=16,
            target_modules=["query_key_value"],
            modules_to_save=["score"],
        ),
    )
    model.print_trainable_parameters()

    def batch(data):
        return tok(
            [q for q, i in data], padding=True, return_tensors="pt"
        ), torch.tensor([i for q, i in data])

    @torch.no_grad()
    def measure():
        model.eval()
        x, y = batch(dataset(True))
        pred = model(**x).logits.argmax(1)
        return int((pred == y).sum())

    result = {"before": measure(), "held_out": 18, "train": 72}
    optim = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=0.0005
    )
    data = dataset()
    for epoch in range(6):
        model.train()
        random.shuffle(data)
        for i in range(0, len(data), 12):
            x, y = batch(data[i : i + 12])
            optim.zero_grad()
            loss = model(**x, labels=y).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1)
            optim.step()
        print(epoch, loss.item(), flush=True)
    result["after"] = measure()
    print(result)
    model.save_pretrained("models/router")
    open("results/training.json", "w").write(json.dumps(result, indent=2))


if __name__ == "__main__":
    train()
