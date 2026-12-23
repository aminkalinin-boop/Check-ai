// Run from the Check-ai browser console or a browser test harness.
async function testGraphicNameChecks() {
  const cases = [
    ['<drawing><docPr descr="C:/Users/Private/ChatGPT Image.png"/><cNvPr name="ChatGPT"/></drawing>', 1],
    ['<drawing><docPr name="Midjourney_01"/></drawing>', 1],
    ['<drawing><docPr title="DALL·E 3"/></drawing>', 1],
    ['<shape alt="Stable Diffusion"/>', 1],
    ['<drawing><docPr descr="Рисунок 2.4 – Этапы оценки"/></drawing>', 0],
    ['<p>ChatGPT</p><drawing><docPr name="NotChatGPT"/></drawing>', 0]
  ];
  for (const [body, expected] of cases) {
    const res = {parts: [], findings: []};
    await graphicNameChecks(res, parseXml('<doc>' + body + '</doc>'));
    const f = res.findings[0];
    if ((f?.value || 0) !== expected || JSON.stringify(res).includes('Private')) throw Error(body);
  }
  const res = {parts: ['word/media/Gemini_Generated_Image.png','word/header1.xml'], findings: []};
  await graphicNameChecks(res, parseXml('<doc/>'), async () => '<doc><docPr name="OpenAI"/></doc>');
  if (res.findings[0]?.value !== 2) throw Error('media/header detection');
}
