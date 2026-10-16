import { SampleEditor, type Seed } from "./sample-editor";
import source from "./personal-world.json";
import "../dashboard/notebook-extra.css";
import "../dashboard/hearth.css";
import "./sample.css";

export default function DemoPage() { return <SampleEditor key="personal" seed={source as Seed} />; }
