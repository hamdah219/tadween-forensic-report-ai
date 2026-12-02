"""Draw Figure 1 (as-built architecture) for the final report as a PNG."""

import logging
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

logger = logging.getLogger(__name__)

FILL_PUBLIC = "#FDE9D9"
FILL_LOOPBACK = "#E2F0D9"
FILL_INTERNAL = "#DCE6F2"
FILL_HOST = "#F2F2F2"
EDGE = "#3B4F66"
LABEL = "#1F3864"
FONT = 6.6
ARROW_FONT = 5.9


def box(ax, cx: float, cy: float, w: float, h: float, text: str, fill: str) -> None:
    """Draw one component box centred on (cx, cy)."""
    ax.add_patch(
        FancyBboxPatch(
            (cx - w / 2, cy - h / 2),
            w,
            h,
            boxstyle="round,pad=0.25,rounding_size=1.2",
            fc=fill,
            ec=EDGE,
            lw=0.8,
        )
    )
    ax.text(cx, cy, text, ha="center", va="center", fontsize=FONT, color="black", linespacing=1.15)


def arrow(
    ax,
    points: list[tuple[float, float]],
    label: str,
    at: int = 0,
    dx: float = 0.0,
    dy: float = 0.0,
    both: bool = False,
) -> None:
    """Draw a polyline arrow; the label sits at the midpoint of segment `at`."""
    for i in range(len(points) - 1):
        last = i == len(points) - 2
        first = i == 0
        style = "-"
        if last and both and first:
            style = "<|-|>"
        elif last:
            style = "-|>"
        elif first and both:
            style = "<|-"
        ax.add_patch(
            FancyArrowPatch(
                points[i],
                points[i + 1],
                arrowstyle=style,
                mutation_scale=7,
                lw=0.75,
                color=EDGE,
                shrinkA=0,
                shrinkB=0,
            )
        )
    (x1, y1), (x2, y2) = points[at], points[at + 1]
    ax.text(
        (x1 + x2) / 2 + dx,
        (y1 + y2) / 2 + dy,
        label,
        ha="center",
        va="center",
        fontsize=ARROW_FONT,
        color=LABEL,
        linespacing=1.1,
        bbox={"boxstyle": "round,pad=0.12", "fc": "white", "ec": "none", "alpha": 0.95},
    )


def boundary(ax, x0: float, y0: float, x1: float, y1: float, label: str, style: str) -> None:
    """Draw a dashed trust or deployment boundary with a label in its top-left corner."""
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=EDGE, lw=0.9, ls=style))
    ax.text(
        x0 + 1, y1 - 1.2, label, ha="left", va="top", fontsize=FONT, color=LABEL, fontweight="bold"
    )


def draw(out: Path) -> None:
    """Render the as-built architecture diagram to `out`."""
    fig = plt.figure(figsize=(6.7, 6.3), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    boundary(
        ax,
        1,
        1,
        99,
        99,
        "Trust boundary: prototype host (MacBook Pro M4 Max, macOS, FileVault). "
        "No case data leaves it.",
        "--",
    )
    boundary(ax, 3, 3, 69, 85, "Docker Compose (Terraform creates networks and volumes)", ":")

    box(ax, 14, 92, 22, 5.5, "Examiner / supervisor\nbrowser", "white")

    box(ax, 14, 77, 20, 7, "proxy\nnginx 1.30.5, TLS\npublishes 443 (80→443)", FILL_PUBLIC)
    box(ax, 36, 77, 15, 7, "prometheus 3.15\n:9090", FILL_INTERNAL)
    box(ax, 59.5, 77, 15, 7, "grafana 13.0\n127.0.0.1:3000", FILL_LOOPBACK)

    box(ax, 14, 62, 20, 7, "web\nGunicorn + Django 5.2\nDRF API, templates :8000", FILL_INTERNAL)
    box(ax, 37, 62, 15, 7, "redis 7.4\nbroker +\nollama_status", FILL_INTERNAL)
    box(ax, 58.5, 62, 17, 7, "worker\nCelery 5.6, conc. 1\nmetrics :9808", FILL_INTERNAL)

    box(ax, 37, 45, 19, 7, "postgres 17\nDBs app + mlflow\n:5432", FILL_INTERNAL)
    box(ax, 58.5, 45, 17, 7, "mlflow 3.16\n127.0.0.1:5000", FILL_LOOPBACK)

    box(ax, 37, 24, 21, 9, "Docker volumes\npostgres_data\npdf_exports\nmlflow_artifacts", "white")

    box(ax, 84, 62, 21, 9, "ollama 0.40.6 (native)\nMetal GPU\nqwen3:8b, :11434", FILL_HOST)
    box(ax, 84, 45, 21, 7, "evaluator\nhost CLI (uv)", FILL_HOST)
    box(ax, 84, 24, 21, 8, "backup\nhost script (launchd)\npg_dump + restic", FILL_HOST)
    box(ax, 84, 8, 21, 6, "backup_repo\nencrypted restic", "white")

    arrow(ax, [(14, 89), (14, 80.8)], "HTTPS 443", dx=6.5, dy=1.0)
    arrow(ax, [(14, 73.2), (14, 65.8)], "HTTP :8000\n(reverse proxy)")
    arrow(ax, [(31, 73.2), (21, 65.8)], "HTTP scrape\n/metrics", dx=1.5)
    arrow(ax, [(41, 73.2), (52, 65.8)], "HTTP scrape\n:9808", dx=-1.5)
    arrow(ax, [(51.7, 77), (43.8, 77)], "HTTP\nquery")
    arrow(ax, [(24.3, 62), (29.3, 62)], "Redis\nqueue", dy=-4.6)
    arrow(ax, [(44.7, 62), (49.8, 62)], "Redis\nqueue", dy=-4.6)
    arrow(ax, [(67.2, 62), (73.3, 62)], "HTTP host.docker.\ninternal:11434", dx=1.5, dy=-5.4)
    arrow(ax, [(19, 58.2), (30, 48.8)], "SQL", dx=-1.8)
    arrow(ax, [(53, 58.2), (44, 48.8)], "SQL", dx=1.8)
    arrow(ax, [(49.8, 45), (46.7, 45)], "SQL", dy=3.0)
    arrow(ax, [(73.3, 45), (67.2, 45)], "HTTP\n127.0.0.1:5000", dx=1.5, dy=-4.8)
    arrow(ax, [(84, 48.8), (84, 57.3)], "HTTP\n127.0.0.1:11434")
    arrow(ax, [(37, 41.2), (37, 28.8)], "file\n(data)", dy=2)
    arrow(ax, [(7, 58.2), (7, 24), (26.3, 24)], "file (PDF)", at=1, dy=1.8)
    arrow(ax, [(56, 41.2), (47.8, 28.8)], "file\n(artifacts)", dx=1.0, dy=-1.5)
    arrow(ax, [(73.3, 22), (47.8, 22)], "file (restic read)", dy=-1.9)
    arrow(ax, [(73.3, 27), (45, 41.2)], "SQL (pg_dump -Fc)", dx=6.5, dy=-2.0)
    arrow(ax, [(84, 19.8), (84, 11.2)], "file (restic,\nencrypted)")

    lx, ly = 6, 13
    for i, (fill, text) in enumerate(
        [
            (FILL_PUBLIC, "Published on host: 443 and 80"),
            (FILL_LOOPBACK, "Published on 127.0.0.1 only"),
            (FILL_INTERNAL, "Internal network only (no host port)"),
            (FILL_HOST, "Native on macOS host (outside Docker)"),
        ]
    ):
        y = ly - i * 2.6
        ax.add_patch(Rectangle((lx, y - 0.9), 2.6, 1.8, fc=fill, ec=EDGE, lw=0.6))
        ax.text(lx + 3.5, y, text, ha="left", va="center", fontsize=FONT - 0.6)

    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=300)
    plt.close(fig)
    logger.info("wrote %s", out)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    draw(Path(sys.argv[1]))
