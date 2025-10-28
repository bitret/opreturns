// Handle deep link: #vout=1, #vout=2, etc.
function handleVoutDeepLink() {
    const hash = window.location.hash;
    if (!hash.startsWith("#vout=")) return;
  
    const vout = hash.slice(6); // "vout=1" -> "1"
    const id = `vout-${vout}`;
    const el = document.getElementById(id);
  
    if (el) {
      // Smooth scroll
      el.scrollIntoView({ behavior: "smooth" });
  
      // Add highlight class
      el.classList.add("highlighted");
      setTimeout(() => {
        el.classList.remove("highlighted");
      }, 2000);
    }
  }
  
  // Toggle hex display
  function toggleHex(el) {
    const full = el.dataset.full;
    const truncated = el.dataset.truncated;

    if (el.classList.contains("expanded")) {
        // Collapse
        el.textContent = truncated;
        el.classList.remove("expanded");
    } else {
        // Expand
        el.textContent = full;
        el.classList.add("expanded");
    }
}
  
  // Copy deep link and show feedback
function copyVoutLink(event, txid, vout) {
  const url = `${window.location.origin}/tx/${txid}.html#vout=${vout}`;
  const button = event.target;

  // Save original text
  const originalText = button.textContent;

  // Copy to clipboard
  const temp = document.createElement('input');
  temp.value = url;
  document.body.appendChild(temp);
  temp.select();
  document.execCommand('copy');
  document.body.removeChild(temp);

  // Update button
  button.textContent = '✓ copied';
  button.style.opacity = '0.8';

  // Revert after 2 seconds
  setTimeout(() => {
      button.textContent = originalText;
      button.style.opacity = '';
  }, 2000);
}
  
  // Fallback for searchBlock
  window.searchBlock = window.searchBlock || function(block) {
    const search = document.getElementById?.('search');
    if (search) {
      search.value = block;
      if (typeof searchData === 'function') searchData();
    }
  };
  
  // Run on load
  document.addEventListener('DOMContentLoaded', handleVoutDeepLink);