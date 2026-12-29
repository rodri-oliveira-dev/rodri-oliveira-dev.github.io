// Keep the primary operation error when cleanup also fails. A cleanup failure
// on its own must still fail the measurement and trigger the existing retry.
async function withBrowserContext(browser, operation) {
  const context = await browser.createBrowserContext();
  let operationSucceeded = false;
  try {
    const result = await operation(context);
    operationSucceeded = true;
    return result;
  } finally {
    try {
      await context.close();
    } catch (error) {
      if (operationSucceeded) throw error;
    }
  }
}

module.exports = { withBrowserContext };
