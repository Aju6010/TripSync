document.getElementById('run-query').addEventListener('click', async () => {
  const output = document.getElementById('out');
  try {
    const response = await fetch('/graphql', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: document.getElementById('q').value }),
    });
    output.textContent = JSON.stringify(await response.json(), null, 2);
  } catch {
    output.textContent = 'Unable to reach the GraphQL API.';
  }
});
