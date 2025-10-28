// templates/index_script.js
let data = [];
    let dataLoaded = false;
    let initialQuery = null;  // Store URL query until data loads
    let lastResults = [];     // Store last filtered results for CSV export
    const resultsDiv = document.getElementById('results');
    const statsDiv = document.getElementById('stats');
    const searchInput = document.getElementById('search');
    const updateTimeSpan = document.getElementById('update-time');

    // Load JSON file
    fetch('/data/opreturn_data.json.gz')
      .then(r => r.arrayBuffer())
      .then(buf => {
        const decompressed = fflate.gunzipSync(new Uint8Array(buf));
        const jsonText = new TextDecoder().decode(decompressed);
        return JSON.parse(jsonText);
      })
      .then(fullData => {
        data = fullData;
        dataLoaded = true;
        statsDiv.textContent = `Ready: ${data.length.toLocaleString()} entries`;
        searchInput.focus();

        // If there was a ?txid=... in the URL, run search now
        if (initialQuery) {
          searchData();
        }

        // Try to get file timestamp
        const tryFile = (path) => {
          fetch(path, { method: 'HEAD' })
            .then(r => {
              const lastMod = r.headers.get('Last-Modified');
              if (lastMod) {
                const date = new Date(lastMod);
                updateTimeSpan.textContent = date.toLocaleString();
              } else {
                throw new Error('No date');
              }
            })
            .catch(() => {
              if (path === 'opreturn_data.json.gz') {
                tryFile('opreturn_data.json');
              } else {
                updateTimeSpan.textContent = 'unknown';
              }
            });
        };
        tryFile('opreturn_data.json.gz');
      })
      .catch(err => {
        console.error('Failed to load data:', err);
        statsDiv.textContent = '❌ Failed to load or decompress data';
        updateTimeSpan.textContent = 'unknown';
      });

    // Debounced search
    let timeoutId;
    searchInput.addEventListener('input', () => {
      clearTimeout(timeoutId);
      timeoutId = setTimeout(searchData, 300);
    });

    function searchData() {
      const q = searchInput.value.trim().toLowerCase();

      if (!dataLoaded) {
        resultsDiv.innerHTML = `<div class="no-results">Loading data... please wait.</div>`;
        statsDiv.textContent = 'Loading data...';
        return;
      }

      if (!data.length) {
        resultsDiv.innerHTML = `<div class="no-results">No data available.</div>`;
        statsDiv.textContent = 'No data';
        return;
      }

      if (!q) {
        resultsDiv.innerHTML = `<div class="no-results">Enter a search term to begin.</div>`;
        statsDiv.textContent = `Ready: ${data.length.toLocaleString()} entries`;
        return;
      }

      const start = performance.now();
      const matches = data.filter(item => {
        return (
          (item.data_utf8 && item.data_utf8.toLowerCase().includes(q)) ||
          (item.data_hex && item.data_hex.includes(q)) ||
          (item.txid && item.txid.includes(q)) ||
          (item.block_height && item.block_height.toString() === q)
        );
      });
      const end = performance.now();
      displayResults(matches, end - start);
    }

    function displayResults(matches, time) {
      if (matches.length === 0) {
        resultsDiv.innerHTML = `<div class="no-results">No results found for "${searchInput.value}".</div>`;
        statsDiv.textContent = `No matches — ${data.length.toLocaleString()} total entries`;
        return;
      }

      const showReadable = document.getElementById('filter-readable')?.checked ?? true;
      const showProtocol   = document.getElementById('filter-protocol')?.checked ?? true;
      const showBinary     = document.getElementById('filter-binary')?.checked ?? true;

      const filtered = matches.filter(item => {
        const utf8 = item.data_utf8;
        const hex = item.data_hex || '';
        const utf8Display = renderUtf8(utf8);

        if (utf8Display.includes('no text') && !hex) {
          return showBinary;
        }
        if (utf8Display.includes('control chars')) {
          return showBinary;
        }
        if (utf8Display.includes('binary data')) {
          if (hex.startsWith('7b2270223a22627463')) return showProtocol; // BRC-20
          if (hex.startsWith('434f5245')) return showProtocol; // Atomicals
          if (hex.startsWith('4558534154')) return showProtocol; // ExSat
          if (hex.startsWith('696d6167652f')) return showProtocol; // image/
          if (hex.startsWith('746578742f')) return showProtocol; // text/
          return showBinary;
        }
        return showReadable;
      });

      const toShow = filtered.slice(0, 100);
      resultsDiv.innerHTML = toShow.map(item => {
        const utf8Display = renderUtf8(item.data_utf8);
        const protocol = getProtocol(item.data_hex);
        const protocolTag = protocol ? `<span class="tag">${protocol.name}</span>` : '';

        return `
          <div class="result">
            <div class="data-utf8">${utf8Display}</div>
            <div class="data-hex" onclick="toggleHex(this)">${truncateHex(item.data_hex)}</div>
            <div class="meta">
              ${protocolTag}
              Block <a href="#block-${item.block_height}" onclick="searchBlock(${item.block_height}); return false;" style="color:var(--accent); text-decoration:none;">${item.block_height}</a> | 
              Size: ${item.size} bytes | 
              <a href="https://mempool.space/tx/${item.txid}" target="_blank">View on mempool</a> | 
              <a href="#" onclick="shareOpReturn('${item.txid}', event); return false;" title="Copy link to this OP_RETURN" style="color:var(--accent); text-decoration:none; font-size:0.9em;">🔗</a>
            </div>
          </div>
        `;
      }).join('');

      // Save results for CSV
      lastResults = filtered;

      // Only show note when needed
      const showingNote = filtered.length > 100 
      ? `<span style="font-size:0.9em; opacity:0.7;">(showing first 100)</span>` 
      : '';

      // Show stats + CSV button
      statsDiv.innerHTML = `
        Found <strong>${filtered.length.toLocaleString()}</strong> matches in ${(time).toFixed(1)}ms 
        ${showingNote}
        <button 
          onclick="downloadCSV()" 
          style="
          margin-left: 10px;
          padding: 6px 10px;
          font-size: 0.9em;
          cursor: pointer;
          background: var(--hover);
          color: var(--text);
          border: 1px solid var(--border);
          border-radius: 4px;
          font-weight: 500;
        "
          title="Exports all matching results with raw UTF-8.">
          Download Raw CSV
        </button>
      `;
    }

    function renderUtf8(utf8) {
      if (!utf8) return '<span style="opacity:0.6">(no text)</span>';

      const invalidChars = (utf8.match(/\uFFFD/g) || []).length;
      if (invalidChars / utf8.length > 0.2) {
        return '<span style="opacity:0.6">(binary data)</span>';
      }

      const controlChars = utf8.match(/[\x00-\x1F\x7F]/g);
      if (controlChars && controlChars.length === utf8.length) {
        return '<span style="opacity:0.6">(control chars)</span>';
      }
      if (controlChars && controlChars.length / utf8.length > 0.5) {
        return '<span style="opacity:0.6">(control chars)</span>';
      }

      let text = utf8.trim();
      if (!text) return '<span style="opacity:0.6">(empty)</span>';

      if (text.startsWith('http://') || text.startsWith('https://')) {
        const urlMatch = text.match(/^(https?:\/\/[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:\/[^\s]*)?)/);
        if (urlMatch) {
          const url = urlMatch[1];
          const escapedUrl = escapeHtml(url);
          const link = `<a href="${escapedUrl}" target="_blank" rel="noopener">${escapedUrl}</a>`;
          const rest = text.slice(url.length);
          const escapedRest = escapeHtml(rest);
          return link + (rest ? ' ' + escapedRest : '');
        }
      }

      if (text.startsWith('www.')) {
        const urlMatch = text.match(/^(www\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:\/[^\s]*)?)/);
        if (urlMatch) {
          const domain = urlMatch[1];
          const href = `https://${domain}`;
          const link = `<a href="${escapeHtml(href)}" target="_blank" rel="noopener">${escapeHtml(domain)}</a>`;
          const rest = text.slice(domain.length);
          const escapedRest = escapeHtml(rest);
          return link + (rest ? ' ' + escapedRest : '');
        }
      }

      // Detect JSON
      if (text.startsWith('{') && text.includes('"')) {
        try {
          const obj = JSON.parse(text);
          const strings = [];
          const scan = (o) => {
            for (const key in o) {
              const val = o[key];
              if (typeof val === 'string') {
                const trimmed = val.trim();
                if (
                  trimmed &&
                  !/^[0-9a-fA-F]{64}$/.test(trimmed) &&
                  !trimmed.startsWith('sha') &&
                  !trimmed.startsWith('text/') &&
                  !trimmed.startsWith('image/') &&
                  !['deploy', 'mint', 'transfer', 'b', 'i', 'p'].includes(trimmed)
                ) {
                  strings.push(trimmed);
                }
              } else if (typeof val === 'object' && val !== null) {
                scan(val);
              }
            }
          };
          scan(obj);

          if (strings.length > 0) {
            const display = strings[0].length > 100 ? strings[0].substring(0, 97) + '...' : strings[0];
            return `<span style="color:#0066cc; font-weight:500">💬 ${escapeHtml(display)}</span>`;
          }
        } catch (e) {}

        return '<span style="color:#d73a49">JSON data</span>';
      }

      if (text.startsWith('data:')) {
        return '<span style="color:#888">Data URI (click to inspect)</span>';
      }

      const domainRegex = /(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}/g;
      const domains = text.match(domainRegex);
      if (domains && domains.length > 0) {
        let highlighted = escapeHtml(text);
        domains.forEach(domain => {
          const href = `https://${domain}`;
          const link = `<a href="${href}" target="_blank" rel="noopener">${domain}</a>`;
          highlighted = highlighted.replace(domain, link);
        });
        return highlighted;
      }

      return escapeHtml(text);
    }

    function getProtocol(hex) {
      if (!hex) return null;
      if (hex.startsWith('434f5245')) return { name: 'Atomicals' };
      if (hex.startsWith('4558534154')) return { name: 'ExSat' };
      if (hex.startsWith('7b2270223a22627463')) return { name: 'BRC-20' };
      if (hex.startsWith('696d6167652f')) return { name: 'Image' };
      if (hex.startsWith('746578742f68746d6c')) return { name: 'HTML' };
      if (hex.startsWith('646174613a')) return { name: 'Data URI' };
      return null;
    }

    function truncateHex(hex) {
      if (!hex) return '(empty)';
      return hex.length > 60 ? hex.substring(0, 57) + '...' : hex;
    }

    function toggleHex(el) {
      const full = el.textContent;
      if (full.endsWith('...')) {
        el.textContent = el.parentNode.dataset.full || full;
      } else {
        el.textContent = truncateHex(full);
      }
    }

    function escapeHtml(text) {
      const div = document.createElement('div');
      div.textContent = text;
      return div.innerHTML;
    }

    function clearSearch() {
      searchInput.value = '';
      resultsDiv.innerHTML = `<div class="no-results">Enter a search term to begin.</div>`;
      statsDiv.textContent = `Ready: ${data.length.toLocaleString()} entries`;
    }

    function updateFilters() {
      if (searchInput.value.trim()) {
        searchData();
      }
    }

    function searchBlock(blockHeight) {
      searchInput.value = blockHeight;
      searchData();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    function shareOpReturn(txid, event) {
      const url = `${window.location.origin}/?txid=${txid}`;
      const tempInput = document.createElement('input');
      tempInput.value = url;
      document.body.appendChild(tempInput);
      tempInput.select();
      document.execCommand('copy');
      document.body.removeChild(tempInput);

      const link = event.target;
      link.textContent = '✓ copied';
      link.style.fontSize = '0.9em';
      link.style.color = '#0066cc';

      setTimeout(() => {
        link.textContent = '🔗';
        link.style.color = 'var(--accent)';
      }, 2000);
    }

    // On page load: check for ?txid=... and store it
    window.addEventListener('DOMContentLoaded', () => {
      const urlParams = new URLSearchParams(window.location.search);
      const txid = urlParams.get('txid');
      if (txid) {
        initialQuery = txid;
        searchInput.value = txid;
      }
    });

    // Download current results as CSV
    function downloadCSV() {
      if (!lastResults || lastResults.length === 0) {
        alert('No results to download.');
        return;
      }

      const headers = ['Block', 'TXID', 'UTF-8', 'Hex', 'Size'];
      
      const escapeField = (text) => {
        if (text == null) text = '';
        return `"${String(text).replace(/"/g, '""')}"`;
      };

      const rows = [headers.join(',')];
      // Warn if exporting a lot
      if (lastResults.length > 1000) {
        const confirm = window.confirm(
          `Exporting ${lastResults.length} results. This may take a moment. Continue?`
        );
        if (!confirm) return;
      }

      lastResults.forEach(item => {
        const row = [
          item.block_height,
          item.txid,
          item.data_utf8 || '',
          item.data_hex || '',
          item.size
        ].map(escapeField).join(',');
        rows.push(row);
      });

      const csv = rows.join('\n');
      const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `opreturns-search-${new Date().toISOString().split('T')[0]}.csv`;
      a.style.display = 'none';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }