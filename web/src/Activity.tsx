import { useEffect, useRef } from "react";
import { init, use } from "echarts/core";
import { PieChart } from "echarts/charts";

import { SVGRenderer } from "echarts/renderers";
import { color, distributionRows, type Edition } from "./data";
use([PieChart, SVGRenderer]);
export function Distribution({
  r,
  pick,
}: {
  r: Edition;
  pick: (s: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const entries = distributionRows(r);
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
          data: entries.map(({ name, count: value }) => ({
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
          <strong>{r.items.length}</strong>Work items
        </span>
      </div>
      <div className="keylist">
        {entries.map(({ name, count: n, percent }) => (
          <button key={name} onClick={() => pick(name)}>
            <i style={{ background: color[name] }} />
            {name}
            <b>{n}</b>
            <span>{percent}%</span>
          </button>
        ))}
        {!entries.length && (
          <span className="subtle">No work items to classify.</span>
        )}
      </div>
    </div>
  );
}
