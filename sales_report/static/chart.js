const canvas = document.querySelector("#trend-chart");
const trendData = document.querySelector("#trend-data");

if (canvas && trendData) {
  const data = JSON.parse(trendData.textContent);
  const context = canvas.getContext("2d");
  const axisValue = new Intl.NumberFormat("pt-BR", { notation: "compact", maximumFractionDigits: 1 });

  function redraw() {
    const { width, height } = canvas.getBoundingClientRect();
    const density = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * density);
    canvas.height = Math.round(height * density);
    context.setTransform(density, 0, 0, density, 0, 0);

    const left = 54;
    const right = width - 21;
    const top = 15;
    const bottom = height - 28;
    if (right <= left) return;
    const highest = Math.max(1, ...data.map(([, cents]) => cents / 100));
    const magnitude = 10 ** Math.floor(Math.log10(highest / 4));
    const step = Math.ceil(highest / (4 * magnitude)) * magnitude;
    const max = step * 4;
    const x = index => data.length === 1 ? (left + right) / 2 : left + (right - left) * index / (data.length - 1);
    const y = value => bottom - (bottom - top) * value / max;
    context.font = "12px Segoe UI, system-ui, sans-serif";
    context.fillStyle = "#506580";
    context.strokeStyle = "#d8e1ed";
    context.textAlign = "right";
    for (let index = 0; index <= 4; index++) {
      const value = index * step;
      const heightAt = y(value);
      context.beginPath();
      context.moveTo(left, heightAt);
      context.lineTo(right, heightAt);
      context.stroke();
      context.fillText(axisValue.format(value), left - 10, heightAt + 4);
    }

    const visibleLabels = Math.max(2, Math.floor((right - left) / 68));
    const labelStep = Math.max(1, Math.ceil((data.length - 1) / (visibleLabels - 1)));
    context.textAlign = "center";
    data.forEach(([label], index) => {
      const last = data.length - 1;
      if (index === 0 || index === last || (index % labelStep === 0 && last - index >= labelStep)) {
        context.fillText(label, Math.min(right - 3, Math.max(left, x(index))), bottom + 20);
      }
    });

    context.strokeStyle = "#145bc4";
    context.lineWidth = 2.5;
    context.lineJoin = "round";
    context.beginPath();
    data.forEach(([, cents], index) => {
      if (index === 0) context.moveTo(x(index), y(cents / 100));
      else context.lineTo(x(index), y(cents / 100));
    });
    context.stroke();
    context.fillStyle = "#145bc4";
    data.forEach(([, cents], index) => {
      context.beginPath();
      context.arc(x(index), y(cents / 100), data.length > 25 ? 2 : 3.4, 0, Math.PI * 2);
      context.fill();
    });
  }

  new ResizeObserver(redraw).observe(canvas);
}
