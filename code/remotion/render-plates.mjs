import {mkdir, readFile} from "node:fs/promises";
import {resolve} from "node:path";
import {bundle} from "@remotion/bundler";
import {openBrowser, renderStill, selectComposition} from "@remotion/renderer";

const [propsPath, jobsPath, output, browserExecutable] = process.argv.slice(2);
const inputProps = {...JSON.parse(await readFile(propsPath, "utf8")), plateOnly: true};
const jobs = JSON.parse(await readFile(jobsPath, "utf8"));
await mkdir(output, {recursive: true});
const serveUrl = await bundle({entryPoint: resolve("index.tsx")});
const browser = await openBrowser("chrome", {browserExecutable});
try {
  const composition = await selectComposition({serveUrl, id: "Lesson", inputProps, puppeteerInstance: browser});
  for (let start = 0; start < jobs.length; start += 4) {
    await Promise.all(jobs.slice(start, start + 4).map(({index, sample}) =>
      renderStill({
        composition, serveUrl, frame: sample, inputProps,
        output: resolve(output, `plate-${index}.png`),
        puppeteerInstance: browser, imageFormat: "png", logLevel: "error",
      }),
    ));
    console.log(`Rendered ${Math.min(start + 4, jobs.length)}/${jobs.length} lesson plates`);
  }
} finally {
  await browser.close({silent: true});
}
