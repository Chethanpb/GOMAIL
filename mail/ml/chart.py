"""Build the local evaluation chart from the same metrics as the JSON report."""
import json
from html import escape

from .text import MODEL


def render(report):
    metrics = report["test_metrics"]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 355" role="img">',
        '<title>GoMail model comparison and held-out confusion matrix</title>',
        '<rect width="900" height="355" rx="16" fill="#f5f6fc"/>',
        '<g font-family="Segoe UI,Arial,sans-serif" fill="#20243c">',
    ]

    def label(x, y, value, size=15, color="#20243c", anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                     f'text-anchor="{anchor}">{escape(str(value))}</text>')

    label(28, 42, "Validation · mean macro F1", 22)
    label(466, 42, "Test · predicted category", 22)
    for i, (name, result) in enumerate(report["cv_macro_f1"].items()):
        y = 84 + 53 * i
        value = result["mean"]
        label(28, y, name)
        label(400, y, f"{value:.2%}", anchor="end")
        color = "#18785f" if name == report["winner"] else "#6562cd"
        parts.append(f'<rect x="28" y="{y+9}" width="372" height="10" rx="5" fill="#dfe2ef"/>')
        parts.append(f'<rect x="28" y="{y+9}" width="{372*value}" height="10" rx="5" fill="{color}"/>')

    for i, category in enumerate(report["matrix_order"]):
        label(613 + 100*i, 84, category.title(), 14, anchor="middle")
        label(466, 132 + 62*i, category.title(), 14)
        for j, count in enumerate(report["confusion_matrix"][i]):
            x, y = 565 + 100*j, 99 + 62*i
            color = "#18785f" if i == j else "#e3e6f4"
            parts.append(f'<rect x="{x}" y="{y}" width="96" height="58" rx="6" fill="{color}"/>')
            label(x+48, y+36, count, 20, "white" if i == j else "#20243c", "middle")
    label(28, 324, f'Winner · {report["winner"]}   /   Test macro F1 · {metrics["macro avg"]["f1-score"]:.2%}')
    label(466, 324, f'Rows show actual labels for {sum(report["test"].values()):,} messages.')
    parts.append("</g></svg>")
    (MODEL.parent / "ml_results.svg").write_text("\n".join(parts) + "\n", encoding="utf8")


if __name__ == "__main__":
    render(json.loads((MODEL.parent / "ml_results.json").read_text(encoding="utf8")))
