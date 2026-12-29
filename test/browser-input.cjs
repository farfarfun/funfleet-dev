// Flutter Web moves focus to a separate editing element and may replace it on the next frame.
module.exports = async function enterField(page, field, value) {
  const attached = () => document.activeElement?.matches('input,textarea');
  const settled = () => page.evaluate(() =>
    new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  for (let attempt = 0; attempt < 3; attempt++) {
    await field.click();
    await settled();
    if (!await page.evaluate(attached)) continue;
    await page.keyboard.press('Control+a');
    await page.keyboard.insertText(value);
    await settled();
    if (await page.evaluate(text => document.activeElement?.value === text, value)) return;
  }
  throw Error('Flutter text field did not retain the requested value');
};
