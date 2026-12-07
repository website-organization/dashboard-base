export function mediaComparison(originalUrl: string | null | undefined, variantUrl: string): HTMLElement {
  const comparison = document.createElement("div");
  comparison.style.display = "grid";
  comparison.style.gridTemplateColumns = "repeat(auto-fit, minmax(min(100%, 240px), 1fr))";
  comparison.style.gap = "16px";
  for (const [label, url] of [...(originalUrl ? [["Original", originalUrl]] : []), ["Bearbeitete Variante", variantUrl]]) {
    const figure = document.createElement("figure");
    figure.style.margin = "0";
    figure.style.minWidth = "0";
    const caption = document.createElement("figcaption");
    caption.textContent = `${label} · volle Auflösung öffnen ↗`;
    const link = document.createElement("a");
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.setAttribute("aria-label", `${label} in voller Auflösung öffnen`);
    const image = document.createElement("img");
    image.src = url;
    image.alt = label;
    image.loading = "lazy";
    image.style.width = "100%";
    image.style.height = "320px";
    image.style.objectFit = "contain";
    link.append(image);
    figure.append(caption, link);
    comparison.append(figure);
  }
  return comparison;
}
