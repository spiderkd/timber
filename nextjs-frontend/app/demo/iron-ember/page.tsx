import { SampleEditor, type Seed } from "../sample-editor";
import source from "./world.json";
import "../../dashboard/notebook-extra.css";
import "../../dashboard/hearth.css";
import "../sample.css";

export default function IronEmberPage() {
  return <SampleEditor key="iron-ember" seed={source as Seed} />;
}
