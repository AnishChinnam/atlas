const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const p = await browser.newPage();
    p.setDefaultTimeout(12000);
    const url =
      process.env.REPLAY_URL || "http://127.0.0.1:8763/atlas/workspace/";
    if (process.env.TEMP_ATLAS === "1") {
      assert.equal(new URL(url).origin, "http://127.0.0.1:8764");
      const response = await p.request.post(
        new URL("/api/auth/register", url).href,
        {
          headers: { "X-Atlas": "1" },
          data: {
            name: "voice" + Date.now(),
            password: require("crypto").randomUUID(),
          },
        },
      );
      assert.equal(response.status(), 200);
    }
    await p.addInitScript(() => {
      window.SpeechRecognition = class {
        start() {
          window.rec = this;
        }
        abort() {}
      };
      speechSynthesis.speak = (u) => {
        window.spoken = u.text;
        u.onstart();
      };
      speechSynthesis.cancel = () => (window.cancelled = true);
    });
    await p.goto(url, { waitUntil: "networkidle" });
    const click = (text) => p.getByText(text, { exact: true }).first().click();
    await click("Ask by voice");
    await p.evaluate(() => window.rec.onerror({ error: "not-allowed" }));
    await p
      .getByText(/Microphone blocked/)
      .first()
      .waitFor();
    await click("Ask by voice");
    await p.evaluate(() =>
      window.rec.onresult({
        results: [
          {
            0: { transcript: "What is the checkout failure rate?" },
            isFinal: true,
          },
        ],
      }),
    );
    await p.waitForFunction(() => window.spoken);
    console.log(await p.evaluate(() => window.spoken));
    await click("Interrupt & ask");
    assert(await p.evaluate(() => window.cancelled));
    await click("Stop voice");
    await p.evaluate(() => {
      window.SpeechRecognition = window.webkitSpeechRecognition = undefined;
    });
    await p.getByText("Ask by voice").first().press("Enter");
    await p
      .getByText(/Voice input unavailable/)
      .first()
      .waitFor();
  } finally {
    await browser.close();
  }
})();
