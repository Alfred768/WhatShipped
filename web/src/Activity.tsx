import { useEffect, useRef } from "react";
import { init, use } from "echarts/core";
import { BarChart, PieChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { fmt, color, type Report } from "./data";
use([BarChart, PieChart, GridComponent, TooltipComponent, SVGRenderer]);
const shades = ["#b77647", "#88a387", "#dfdcd7"];
const keys = ["merged", "direct", "other"] as const;
const names = ["Merged PRs", "Direct commits", "Other events"];
export function Activity({
  r,
  select,
}: {
  r: Report;
  select: (s: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const days = r.series;
  useEffect(() => {
    const node = ref.current!,
      chart = init(node, undefined, { renderer: "svg" });
    chart.setOption({
      animation: !matchMedia("(prefers-reduced-motion: reduce)").matches,
      animationDuration: 480,
      textStyle: { fontFamily: "Inter Variable, sans-serif" },
      grid: { left: 30, right: 5, top: 10, bottom: 4 },
      tooltip: {
        trigger: "axis",
        confine: true,
        backgroundColor: "#20201e",
        textStyle: { color: "#fff", fontSize: 12 },
        borderWidth: 0,
        axisPointer: {
          type: "shadow",
          shadowStyle: { color: "rgba(177,110,60,.06)" },
        },
      },
      xAxis: {
        type: "category",
        data: days.map((d) => fmt(d.day)),
        axisTick: { show: false },
        axisLine: { show: false },
        axisLabel: { show: false },
      },
      yAxis: {
        type: "value",
        minInterval: 1,
        splitNumber: 3,
        axisLabel: { color: "#858585", fontSize: 10 },
        splitLine: { lineStyle: { type: "dashed", color: "#e8e8e8" } },
      },
      series: keys.map((key, i) => ({
        name: names[i],
        type: "bar",
        barMaxWidth: 15,
        barGap: "18%",
        itemStyle: { color: shades[i], borderRadius: [4, 4, 0, 0] },
        data: days.map((d) => (d.future ? null : d[key])),
      })),
    });
    chart.getZr().on("click", (e) => {
      const x = chart.convertFromPixel(
        { xAxisIndex: 0 },
        e.offsetX,
      ) as unknown as number;
      if (days[x] && !days[x].future) select(days[x].day);
    });
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(node);
    return () => {
      ro.disconnect();
      chart.dispose();
    };
  }, [r]);
  return (
    <div className="activity">
      <div className="legend">
        {names.map((n, i) => (
          <span key={n}>
            <i style={{ background: shades[i] }} />
            {n}
          </span>
        ))}
      </div>
      <div ref={ref} className="bars" aria-hidden />
      <div className="dates">
        {days.map((d) => (
          <button
            key={d.day}
            disabled={d.future}
            aria-label={
              fmt(d.day) +
              ", " +
              keys.map((k, i) => d[k] + " " + names[i]).join(", ")
            }
            aria-pressed={r.period === "daily-" + d.day}
            onClick={() => select(d.day)}
          >
            {fmt(d.day, { weekday: "short" })} <b>{Number(d.day.slice(-2))}</b>
          </button>
        ))}
      </div>
    </div>
  );
}
export function Distribution({
  r,
  pick,
}: {
  r: Report;
  pick: (s: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const entries = Object.entries(r.distribution).sort((a, b) => b[1] - a[1]);
  useEffect(() => {
    const node = ref.current!,
      chart = init(node, undefined, { renderer: "svg" });
    chart.setOption({
      animation: !matchMedia("(prefers-reduced-motion: reduce)").matches,
      animationDuration: 530,
      series: [
        {
          type: "pie",
          radius: ["70%", "94%"],
          avoidLabelOverlap: true,
          label: { show: false },
          itemStyle: { borderWidth: 2, borderColor: "#fff", borderRadius: 5 },
          data: entries.map(([name, value]) => ({
            name,
            value,
            itemStyle: { color: color[name] },
          })),
          emptyCircleStyle: { color: "#eef0f7" },
        },
      ],
    });
    chart.on("click", (e) => pick(e.name));
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(node);
    return () => {
      ro.disconnect();
      chart.dispose();
    };
  }, [r]);
  return (
    <div className="distribution">
      <div className="donutBody">
        <div ref={ref} className="pie" />
        <span>
          <strong>{r.stats.changes}</strong>Changes
        </span>
      </div>
      <div className="keylist">
        {entries.map(([name, n]) => (
          <button key={name} onClick={() => pick(name)}>
            <i style={{ background: color[name] }} />
            {name}
            <b>{n}</b>
            <span>{Math.round((100 * n) / r.stats.changes)}%</span>
          </button>
        ))}
        {!entries.length && (
          <span className="subtle">No changes in this period.</span>
        )}
      </div>
    </div>
  );
}
