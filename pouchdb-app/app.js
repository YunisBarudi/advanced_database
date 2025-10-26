const CONFIG = {
    localDbName: 'unemployment_local',
    remoteDbUrl: 'http://localhost:5984/countries_db',
    remoteOptions: {
        auth: {
            username: 'admin',
            password: 'mtu12345'
        }
    }
};

let localDB;
let remoteDB;
let syncHandler;
let allCountries = [];

document.addEventListener('DOMContentLoaded', function() {
    initializeDatabases();
    loadCountries();
    updateStats();
});

function initializeDatabases() {
    try {
        localDB = new PouchDB(CONFIG.localDbName);
        remoteDB = new PouchDB(CONFIG.remoteDbUrl, CONFIG.remoteOptions);
        
        console.log('Databases initialized successfully');
        updateStatus('Initialized', 'connected');
    } catch (error) {
        console.error('Error initializing databases:', error);
        updateStatus('Error: ' + error.message, 'error');
    }
}

async function saveCountry(event) {
    event.preventDefault();
    
    const docId = document.getElementById('docId').value;
    const docRev = document.getElementById('docRev').value;
    
    const countryData = {
        'Country Name': document.getElementById('countryName').value.trim(),
        'Country Code': document.getElementById('capital').value.trim().toUpperCase(),
        '2021': parseFloat(document.getElementById('population').value) || 0,
        '2020': parseFloat(document.getElementById('continent').value) || 0,
        timestamp: new Date().toISOString()
    };
    
    try {
        let result;
        
        if (docId && docRev) {
            countryData._id = docId;
            countryData._rev = docRev;
            result = await localDB.put(countryData);
            console.log('Country updated:', result);
            alert('Country unemployment data updated successfully!');
        } else {
            countryData._id = countryData['Country Code'];
            result = await localDB.put(countryData);
            console.log('Country created:', result);
            alert('Country unemployment data added successfully!');
        }
        
        clearForm();
        loadCountries();
        updateStats();
        
    } catch (error) {
        console.error('Error saving country:', error);
        if (error.status === 409) {
            alert('Error: A country with this code already exists!');
        } else {
            alert('Error saving country: ' + error.message);
        }
    }
}

async function loadCountries() {
    try {
        updateStatus('Loading countries...', 'syncing');
        
        const result = await localDB.allDocs({
            include_docs: true,
            attachments: false
        });
        
        allCountries = result.rows
            .filter(row => !row.id.startsWith('_design/'))
            .map(row => row.doc);
        
        console.log(`Loaded ${allCountries.length} countries from local DB`);
        
        displayCountries(allCountries);
        updateStats();
        updateStatus(`Loaded ${allCountries.length} countries`, 'connected');
        
    } catch (error) {
        console.error('Error loading countries:', error);
        updateStatus('Error loading countries', 'error');
        document.getElementById('countriesList').innerHTML = 
            '<p class="empty-state">Error loading countries</p>';
    }
}

function displayCountries(countries) {
    const listContainer = document.getElementById('countriesList');
    
    if (countries.length === 0) {
        listContainer.innerHTML = '<p class="empty-state">No countries found. Add your first country!</p>';
        return;
    }
    
    countries.sort((a, b) => {
        const nameA = a['Country Name'] || '';
        const nameB = b['Country Name'] || '';
        return nameA.localeCompare(nameB);
    });
    
    const html = countries.map(country => {
        const countryName = country['Country Name'] || 'Unknown';
        const countryCode = country['Country Code'] || 'N/A';
        const rate2021 = country['2021'] !== undefined ? country['2021'].toFixed(2) + '%' : 'N/A';
        const rate2020 = country['2020'] !== undefined ? country['2020'].toFixed(2) + '%' : 'N/A';
        
        return `
        <div class="country-item" data-id="${country._id}">
            <div class="country-header">
                <div class="country-name">${countryName}</div>
                <div class="country-actions">
                    <button class="btn btn-warning btn-small" onclick="editCountry('${country._id}')">
                        Edit
                    </button>
                    <button class="btn btn-danger btn-small" onclick="deleteCountry('${country._id}', '${countryName}')">
                        Delete
                    </button>
                </div>
            </div>
            <div class="country-details">
                <div class="country-detail">
                    <span class="detail-label">Country Code:</span>
                    <span class="detail-value">${countryCode}</span>
                </div>
                <div class="country-detail">
                    <span class="detail-label">Unemployment 2021:</span>
                    <span class="detail-value">${rate2021}</span>
                </div>
                <div class="country-detail">
                    <span class="detail-label">Unemployment 2020:</span>
                    <span class="detail-value">${rate2020}</span>
                </div>
                <div class="country-detail">
                    <span class="detail-label">Last Updated:</span>
                    <span class="detail-value">${formatDate(country.timestamp)}</span>
                </div>
            </div>
        </div>
    `;
    }).join('');
    
    listContainer.innerHTML = html;
}

async function editCountry(docId) {
    try {
        const doc = await localDB.get(docId);
        
        document.getElementById('docId').value = doc._id;
        document.getElementById('docRev').value = doc._rev;
        document.getElementById('countryName').value = doc['Country Name'] || '';
        document.getElementById('capital').value = doc['Country Code'] || '';
        document.getElementById('population').value = doc['2021'] || '';
        document.getElementById('continent').value = doc['2020'] || '';
        
        document.getElementById('countryForm').scrollIntoView({ behavior: 'smooth' });
        document.getElementById('countryName').focus();
        
        console.log('Editing country:', doc['Country Name']);
        
    } catch (error) {
        console.error('Error loading country for edit:', error);
        alert('Error loading country data');
    }
}

async function deleteCountry(docId, countryName) {
    if (!confirm(`Are you sure you want to delete "${countryName}"?`)) {
        return;
    }
    
    try {
        const doc = await localDB.get(docId);
        const result = await localDB.remove(doc);
        
        console.log('Country deleted:', result);
        alert(`"${countryName}" has been deleted`);
        
        loadCountries();
        updateStats();
        
    } catch (error) {
        console.error('Error deleting country:', error);
        alert('Error deleting country: ' + error.message);
    }
}

function startSync() {
    if (syncHandler) {
        console.log('Sync already running');
        return;
    }
    
    try {
        updateStatus('Starting synchronization...', 'syncing');
        
        syncHandler = localDB.sync(remoteDB, {
            live: true,
            retry: true,
            back_off_function: (delay) => {
                if (delay === 0) {
                    return 1000;
                }
                return Math.min(delay * 2, 60000);
            }
        })
        .on('change', function(info) {
            console.log('Sync change:', info.direction, info);
            updateStatus(`Syncing... (${info.direction})`, 'syncing');
            loadCountries();
        })
        .on('paused', function(err) {
            if (err) {
                console.log('Sync paused with error:', err);
                updateStatus('Sync paused (error)', 'error');
            } else {
                console.log('Sync paused (up to date)');
                updateStatus('Synced & Live', 'connected');
            }
        })
        .on('active', function() {
            console.log('Sync active');
            updateStatus('Syncing...', 'syncing');
        })
        .on('denied', function(err) {
            console.error('Sync denied:', err);
            updateStatus('Sync denied', 'error');
        })
        .on('complete', function(info) {
            console.log('Sync complete:', info);
            updateStatus('Sync complete', 'connected');
        })
        .on('error', function(err) {
            console.error('Sync error:', err);
            updateStatus('Sync error: ' + err.message, 'error');
            alert('Sync error: ' + err.message + '\n\nMake sure CouchDB is running at ' + CONFIG.remoteDbUrl);
        });
        
        console.log('Continuous sync started');
        
    } catch (error) {
        console.error('Error starting sync:', error);
        updateStatus('Error: ' + error.message, 'error');
        alert('Error starting sync: ' + error.message);
    }
}

function stopSync() {
    if (syncHandler) {
        syncHandler.cancel();
        syncHandler = null;
        console.log('Sync stopped');
        updateStatus('Sync stopped', 'connected');
        alert('Synchronization stopped');
    } else {
        console.log('No sync running');
        alert('No synchronization is running');
    }
}

async function pushToRemote() {
    try {
        updateStatus('Pushing to remote...', 'syncing');
        const result = await localDB.replicate.to(remoteDB);
        console.log('Push complete:', result);
        updateStatus('Pushed to remote', 'connected');
        alert('Data pushed to CouchDB successfully!');
    } catch (error) {
        console.error('Push error:', error);
        updateStatus('Push error', 'error');
        alert('Error pushing to CouchDB: ' + error.message);
    }
}

async function pullFromRemote() {
    try {
        updateStatus('Pulling from remote...', 'syncing');
        const result = await localDB.replicate.from(remoteDB);
        console.log('Pull complete:', result);
        await loadCountries();
        updateStatus('Pulled from remote', 'connected');
        alert('Data pulled from CouchDB successfully!');
    } catch (error) {
        console.error('Pull error:', error);
        updateStatus('Pull error', 'error');
        alert('Error pulling from CouchDB: ' + error.message);
    }
}

function filterCountries() {
    const searchTerm = document.getElementById('searchInput').value.toLowerCase();
    
    const filtered = allCountries.filter(country => {
        const name = (country['Country Name'] || '').toLowerCase();
        const code = (country['Country Code'] || '').toLowerCase();
        return name.includes(searchTerm) || code.includes(searchTerm);
    });
    
    displayCountries(filtered);
}

function clearForm() {
    document.getElementById('countryForm').reset();
    document.getElementById('docId').value = '';
    document.getElementById('docRev').value = '';
}

function updateStatus(text, status) {
    const statusElement = document.getElementById('syncStatus');
    const statusText = document.getElementById('statusText');
    const statusIndicator = document.getElementById('statusIndicator');
    
    statusText.textContent = text;
    
    statusElement.classList.remove('connected', 'syncing', 'error');
    
    if (status) {
        statusElement.classList.add(status);
    }
}

async function updateStats() {
    try {
        const info = await localDB.info();
        document.getElementById('totalCount').textContent = allCountries.length;
        document.getElementById('localDbName').textContent = CONFIG.localDbName;
    } catch (error) {
        console.error('Error updating stats:', error);
    }
}

function formatDate(timestamp) {
    if (!timestamp) return 'N/A';
    const date = new Date(timestamp);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
}

async function clearLocalDatabase() {
    if (!confirm('This will delete ALL local data. Are you sure?')) {
        return;
    }
    
    try {
        await localDB.destroy();
        console.log('Local database cleared');
        alert('Local database cleared. Reloading...');
        location.reload();
    } catch (error) {
        console.error('Error clearing database:', error);
        alert('Error clearing database: ' + error.message);
    }
}

window.saveCountry = saveCountry;
window.loadCountries = loadCountries;
window.editCountry = editCountry;
window.deleteCountry = deleteCountry;
window.startSync = startSync;
window.stopSync = stopSync;
window.filterCountries = filterCountries;
window.clearForm = clearForm;
window.pushToRemote = pushToRemote;
window.pullFromRemote = pullFromRemote;
window.clearLocalDatabase = clearLocalDatabase;

console.log('PouchDB CRUD App initialized');
