import { LineChart } from "./LineChart";
import { courseName, todayIso, trend } from "./logic";
import type { StudentData } from "./types";
import { Card, color, Empty } from "./ui";

const points = (data: StudentData) => trend(data.snapshots, todayIso(new Date()));
const Waiting = () => (
  <Empty>The line starts once there are two days of grades. One point is added each evening.</Empty>
);

export function AverageTrend({ data }: { data: StudentData }) {
  const p = points(data).filter(s => s.average !== null);
  if (!p.length) return <MissingTrend data={data} />; // letters only: nothing to average
  return (
    <Card title="30-Day Grade Trend" note="Average of the classes that have a percentage">
      {p.length > 1 ? (
        <LineChart
          label="Overall average by day"
          unit="%"
          dates={p.map(s => s.date)}
          series={[{ name: "Average", color: "var(--s1)", values: p.map(s => s.average) }]}
        />
      ) : (
        <Waiting />
      )}
    </Card>
  );
}

export function CourseTrend({ data }: { data: StudentData }) {
  const p = points(data),
    graded = data.state.courses.filter(c => c.grade);
  const series = graded
    .map((c, i) => ({
      name: courseName(c.name),
      color: color(i),
      percent: c.percent,
      values: p.map(s => s.courses[c.courseId]?.percent ?? null),
    }))
    .filter(s => s.percent !== null);
  if (!series.length) return null;
  return (
    <Card title="Grades by Class" note="Choose a class below the chart to see it alone">
      {p.length > 1 ? (
        <LineChart label="Percentage in each class by day" unit="%" dates={p.map(s => s.date)} series={series} />
      ) : (
        <Waiting />
      )}
    </Card>
  );
}

export function MissingTrend({ data }: { data: StudentData }) {
  const p = points(data);
  return (
    <Card title="Missing Work Over Time" note="All assignments marked missing, including earlier terms">
      {p.length > 1 ? (
        <LineChart
          label="Missing assignments by day"
          fromZero
          dates={p.map(s => s.date)}
          series={[{ name: "Missing", color: "var(--s1)", values: p.map(s => s.pastDue) }]}
        />
      ) : (
        <Waiting />
      )}
    </Card>
  );
}
