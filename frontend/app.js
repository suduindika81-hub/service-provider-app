// API Base URL (ස්වයංක්‍රීයව හඳුනා ගනී)
const API = window.location.origin + '/api';

// ---------- Global Variables ----------
let customerGPS = null;
let selectedRating = 0;
let currentRatingProviderId = null;
let currentRatingProviderName = null;
let verifiedPhone = null;

// ---------- Helper Functions ----------
function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/[&<>]/g, function(m) {
        if (m === '&') return '&amp;';
        if (m === '<') return '&lt;';
        if (m === '>') return '&gt;';
        return m;
    });
}

function closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.style.display = 'none';
}

function showModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.style.display = 'flex';
}

// ---------- Badge System ----------
function getBadgeIcon(badgeLevel) {
    if (badgeLevel === 'silver') return '🥈';
    if (badgeLevel === 'gold') return '🥇';
    if (badgeLevel === 'platinum') return '💎';
    if (badgeLevel === 'diamond') return '🔷';
    return '⭐';
}

function getBadgeBg(badgeLevel) {
    if (badgeLevel === 'silver') return '#95a5a6';
    if (badgeLevel === 'gold') return '#f1c40f';
    if (badgeLevel === 'platinum') return '#9b59b6';
    if (badgeLevel === 'diamond') return '#3498db';
    return '#27ae60';
}

function getBadgeName(badgeLevel) {
    if (badgeLevel === 'silver') return 'රිදී';
    if (badgeLevel === 'gold') return 'රන්';
    if (badgeLevel === 'platinum') return 'ප්ලැටිනම්';
    if (badgeLevel === 'diamond') return 'ඩයමන්ඩ්';
    return 'නවක';
}

function displayStars(rating) {
    const full = Math.floor(rating);
    const half = rating % 1 >= 0.5;
    let stars = '★'.repeat(full);
    if (half) stars += '½';
    stars += '☆'.repeat(5 - Math.ceil(rating));
    return stars;
}

// ---------- GPS Location (Index Page) ----------
function initGPS() {
    if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
            (position) => {
                customerGPS = `${position.coords.latitude},${position.coords.longitude}`;
                const gpsInput = document.getElementById('customerGPS');
                if (gpsInput) gpsInput.value = customerGPS;
                const gpsStatus = document.getElementById('gpsStatus');
                if (gpsStatus) gpsStatus.innerHTML = `📍 GPS: ${customerGPS}`;
            },
            () => {
                const gpsStatus = document.getElementById('gpsStatus');
                if (gpsStatus) gpsStatus.innerHTML = '⚠️ GPS permission denied. Please enable location.';
            }
        );
    }
}

// ---------- Load Providers (Index Page) ----------
async function loadProviders() {
    try {
        const res = await fetch(`${API}/providers`);
        const providers = await res.json();
        const container = document.getElementById('providersList');
        
        if (!container) return;
        
        if (providers.length === 0) {
            container.innerHTML = '<p style="text-align:center;">තවමත් සක්‍රිය කාර්මිකයන් නැත. පසුව නැවත උත්සාහ කරන්න.</p>';
            return;
        }
        
        container.innerHTML = providers.map(p => {
            const badgeIcon = getBadgeIcon(p.badge_level);
            const badgeBg = getBadgeBg(p.badge_level);
            const starsDisplay = displayStars(p.average_rating || 0);
            return `
                <div class="provider-card">
                    ${p.badge_level ? `<div class="badge-container" style="background:${badgeBg}; color:white;">${badgeIcon}</div>` : ''}
                    <h3>${escapeHtml(p.name)} 
                        <span class="trust-score">⭐ ${p.average_rating || 0} (${p.total_ratings || 0} ඇගයීම්)</span>
                    </h3>
                    <div class="stars-display">${starsDisplay}</div>
                    <p>📍 ${escapeHtml(p.address || 'දක්වා නැත')}</p>
                    <p>📞 ${escapeHtml(p.phone)}</p>
                    <p>💼 ${escapeHtml(p.job_experience || 'සාමාන්‍ය සේවා')} (වසර ${p.experience_years || 0})</p>
                    ${p.badge_level ? `<div class="badge-info">🏆 ${getBadgeName(p.badge_level)} ලාංඡනය - තරු ${p.total_stars || 0} ක්</div>` : `<div class="badge-info">⭐ තරු ${p.total_stars || 0} ක් (තවත් ${5 - (p.total_stars || 0)} තරු එකතු කර රිදී ලාංඡනය ලබාගන්න)</div>`}
                    <button class="request-btn" onclick="openRequestModal('${p.id}')">📩 සේවාව ඉල්ලන්න</button>
                    <button class="rating-btn" onclick="openRatingModal('${p.id}', '${escapeHtml(p.name)}')">⭐ සේවාව ඇගයීම</button>
                </div>
            `;
        }).join('');
    } catch (err) {
        console.error('Error loading providers:', err);
        const container = document.getElementById('providersList');
        if (container) container.innerHTML = '<p style="text-align:center;">සේවාදායකයට සම්බන්ධ වීමට නොහැකියි.</p>';
    }
}

// ---------- Request Service Modal ----------
function openRequestModal(providerId) {
    if (!customerGPS) {
        alert('සේවාවක් ඉල්ලීමට කරුණාකර GPS සක්‍රිය කරන්න');
        return;
    }
    const providerIdInput = document.getElementById('providerId');
    const customerGPSInput = document.getElementById('customerGPS');
    if (providerIdInput) providerIdInput.value = providerId;
    if (customerGPSInput) customerGPSInput.value = customerGPS;
    
    showModal('requestModal');
    const form = document.getElementById('serviceRequestForm');
    if (form) form.reset();
    const responseDiv = document.getElementById('requestResponse');
    if (responseDiv) responseDiv.style.display = 'none';
}

// ---------- Rating Modal ----------
function openRatingModal(providerId, providerName) {
    currentRatingProviderId = providerId;
    currentRatingProviderName = providerName;
    const nameSpan = document.getElementById('ratingProviderName');
    if (nameSpan) nameSpan.innerHTML = `🔧 ${providerName}`;
    const providerIdInput = document.getElementById('ratingProviderId');
    if (providerIdInput) providerIdInput.value = providerId;
    
    selectedRating = 0;
    updateStarsDisplay(0);
    showModal('ratingModal');
    const responseDiv = document.getElementById('ratingResponse');
    if (responseDiv) responseDiv.style.display = 'none';
}

function updateStarsDisplay(rating) {
    selectedRating = rating;
    const starsDiv = document.getElementById('ratingStarsSelect');
    if (starsDiv) {
        starsDiv.innerHTML = '★★★★★'.split('').map((_, i) => i < rating ? '★' : '☆').join('');
    }
}

async function submitRating() {
    if (selectedRating < 1 || selectedRating > 5) {
        alert('කරුණාකර තරු ප්‍රමාණයක් තෝරන්න (1-5)');
        return;
    }
    const customerName = prompt('ඔබගේ නම ඇතුළත් කරන්න (ඇගයීම සඳහා):');
    if (!customerName) return;
    
    try {
        const res = await fetch(`${API}/rate-provider`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                provider_id: currentRatingProviderId, 
                rating: selectedRating,
                customer_name: customerName
            })
        });
        const data = await res.json();
        const responseDiv = document.getElementById('ratingResponse');
        if (responseDiv) {
            responseDiv.style.display = 'block';
            if (res.ok) {
                responseDiv.innerHTML = `<div style="background:#d4edda; padding:15px; border-radius:10px;">✅ ${data.message}<br>⭐ නව සාමාන්‍යය: ${data.provider.average_rating}<br>🏆 ලාංඡනය: ${data.provider.badge_level || 'තවම නැත'}</div>`;
                setTimeout(() => closeModal('ratingModal'), 2000);
                loadProviders();
            } else {
                responseDiv.innerHTML = `<div style="background:#f8d7da; padding:15px; border-radius:10px;">❌ ${data.error}</div>`;
            }
        }
    } catch (err) {
        alert('සේවාදායකයට සම්බන්ධ වීමට නොහැකියි');
    }
}

// ---------- Service Request Form Submit ----------
async function submitServiceRequest(e) {
    if (e) e.preventDefault();
    
    const customerName = document.getElementById('customerName')?.value;
    const customerPhone = document.getElementById('customerPhone')?.value;
    const message = document.getElementById('requestMessage')?.value;
    const providerId = document.getElementById('providerId')?.value;
    const customerGps = document.getElementById('customerGPS')?.value;
    
    if (!customerName || !customerPhone) {
        alert('කරුණාකර නම සහ දුරකථන අංකය ඇතුළත් කරන්න');
        return;
    }
    
    try {
        const res = await fetch(`${API}/request-service`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                customer_name: customerName, 
                customer_phone: customerPhone, 
                provider_id: providerId, 
                message: message || '',
                customer_gps: customerGps || ''
            })
        });
        const data = await res.json();
        const responseDiv = document.getElementById('requestResponse');
        if (responseDiv) {
            responseDiv.style.display = 'block';
            if (res.ok) {
                responseDiv.innerHTML = `<div style="background:#d4edda; padding:15px; border-radius:10px;">✅ ${data.message}<br>📞 කාර්මිකයා: ${data.provider_name}<br>⭐ ශ්‍රේණිගත කිරීම: ${data.provider_rating}</div>`;
                setTimeout(() => closeModal('requestModal'), 3000);
            } else {
                responseDiv.innerHTML = `<div style="background:#f8d7da; padding:15px; border-radius:10px;">❌ ${data.error}</div>`;
            }
        }
    } catch (err) {
        alert('සේවාදායකයට සම්බන්ධ වීමට නොහැකියි');
    }
}

// ---------- Provider Registration (Dashboard Page) ----------
async function sendOTP() {
    const phone = document.getElementById('phone')?.value;
    if (!phone || phone.length < 10) {
        alert('වලංගු දුරකථන අංකයක් ඇතුළත් කරන්න');
        return;
    }
    try {
        const res = await fetch(`${API}/send-otp`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ phone })
        });
        const data = await res.json();
        alert(`OTP: ${data.simulated_otp}`);
        const otpSection = document.getElementById('otpSection');
        if (otpSection) otpSection.style.display = 'block';
    } catch (err) {
        alert('සේවාදායකයට සම්බන්ධ වීමට නොහැකියි');
    }
}

async function verifyOTP() {
    const phone = document.getElementById('phone')?.value;
    const otp = document.getElementById('otp')?.value;
    if (!otp) {
        alert('OTP කේතය ඇතුළත් කරන්න');
        return;
    }
    try {
        const res = await fetch(`${API}/verify-otp`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ phone, otp })
        });
        const data = await res.json();
        if (res.ok) {
            alert('දුරකථන අංකය සත්‍යාපනය විය!');
            verifiedPhone = phone;
        } else {
            alert(data.error);
        }
    } catch (err) {
        alert('සේවාදායකයට සම්බන්ධ වීමට නොහැකියි');
    }
}

async function registerProvider(e) {
    if (e) e.preventDefault();
    
    if (!verifiedPhone) {
        alert('පළමුව OTP සත්‍යාපනය කරන්න');
        return;
    }
    
    const formData = new FormData();
    const fields = ['name', 'phone', 'id_number', 'address', 'gps_location', 'job_experience', 'experience_years'];
    fields.forEach(field => {
        const el = document.getElementById(field);
        if (el && el.value) formData.append(field, el.value);
    });
    
    const fileFields = ['id_photo_front', 'id_photo_back', 'police_report'];
    fileFields.forEach(field => {
        const el = document.getElementById(field);
        if (el && el.files[0]) formData.append(field, el.files[0]);
    });
    
    for (let i = 1; i <= 3; i++) {
        const cert = document.getElementById(`certificate_${i}`);
        if (cert && cert.files[0]) formData.append(`certificate_${i}`, cert.files[0]);
    }
    
    try {
        const res = await fetch(`${API}/provider/register`, { method: 'POST', body: formData });
        const data = await res.json();
        const msgDiv = document.getElementById('message');
        if (msgDiv) {
            if (res.ok) {
                msgDiv.className = 'message success';
                msgDiv.style.display = 'block';
                msgDiv.innerText = data.message;
                setTimeout(() => { window.location.href = '/'; }, 3000);
            } else {
                msgDiv.className = 'message error';
                msgDiv.style.display = 'block';
                msgDiv.innerText = data.error;
            }
        }
    } catch (err) {
        alert('සේවාදායකයට සම්බන්ධ වීමට නොහැකියි');
    }
}

// ---------- Complaint Form Submit ----------
async function submitComplaint(e) {
    if (e) e.preventDefault();
    
    const data = {
        customer_name: document.getElementById('customerName')?.value,
        customer_phone: document.getElementById('customerPhone')?.value,
        provider_name: document.getElementById('providerName')?.value,
        provider_id: document.getElementById('providerId')?.value || 'unknown',
        complaint_text: document.getElementById('complaintText')?.value
    };
    
    if (!data.customer_name || !data.customer_phone || !data.complaint_text) {
        alert('කරුණාකර සියලු අවශ්‍ය තොරතුරු පුරවන්න');
        return;
    }
    
    try {
        const res = await fetch(`${API}/complaint`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        const result = await res.json();
        const msgDiv = document.getElementById('message');
        if (msgDiv) {
            if (res.ok) {
                msgDiv.className = 'message success';
                msgDiv.style.display = 'block';
                msgDiv.innerText = result.message;
                document.getElementById('complaintForm')?.reset();
                setTimeout(() => { window.location.href = '/'; }, 2000);
            } else {
                msgDiv.className = 'message error';
                msgDiv.style.display = 'block';
                msgDiv.innerText = result.error;
            }
        }
    } catch (err) {
        alert('සේවාදායකයට සම්බන්ධ වීමට නොහැකියි');
    }
}

// ---------- Verify Provider ----------
async function verifyProvider() {
    const searchValue = document.getElementById('searchInput')?.value.trim();
    if (!searchValue) {
        alert('හැඳුනුම්පත් අංකය හෝ දුරකථන අංකය ඇතුළත් කරන්න');
        return;
    }
    
    const isPhone = /^07\d{8}$/.test(searchValue);
    const body = isPhone ? { phone: searchValue } : { id_number: searchValue };
    
    try {
        const res = await fetch(`${API}/verify-provider`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        const data = await res.json();
        const resultDiv = document.getElementById('result');
        if (resultDiv) {
            if (!res.ok) {
                resultDiv.style.display = 'block';
                resultDiv.innerHTML = `<div style="color:red; padding:20px;">❌ ${data.error}</div>`;
                return;
            }
            
            resultDiv.style.display = 'block';
            resultDiv.innerHTML = `
                <h3>🔧 කාර්මිකයාගේ තොරතුරු</h3>
                <p><strong>නම:</strong> ${escapeHtml(data.name)}</p>
                <p><strong>දුරකථන:</strong> ${escapeHtml(data.phone)}</p>
                <p><strong>ලිපිනය:</strong> ${escapeHtml(data.address)}</p>
                <p><strong>පළපුරුද්ද:</strong> ${escapeHtml(data.job_experience)} (වසර ${data.experience_years})</p>
                <p><strong>තරු ප්‍රමාණය:</strong> ⭐ ${data.total_stars || 0} (${data.total_ratings || 0} ඇගයීම්)</p>
                <p><strong>සාමාන්‍ය ශ්‍රේණිගත කිරීම:</strong> ${data.average_rating || 0}</p>
                <p><strong>තත්වය:</strong> ${data.status === 'active' ? '✅ සක්‍රිය' : '⏳ පරීක්ෂාවේ'}</p>
                <hr>
                <p style="font-size:12px; color:#666;">සටහන: රහස්‍ය ලේඛන (හැඳුනුම්පත්, පොලිස් වාර්තාව) බැලීමට Admin panel එකට පිවිසෙන්න.</p>
            `;
        }
    } catch (err) {
        alert('සේවාදායකයට සම්බන්ධ වීමට නොහැකියි');
    }
}

// ---------- Search Filter ----------
function initSearchFilter() {
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        searchInput.addEventListener('input', function() {
            const searchTerm = this.value.toLowerCase();
            document.querySelectorAll('.provider-card').forEach(card => {
                const text = card.innerText.toLowerCase();
                card.style.display = text.includes(searchTerm) ? 'block' : 'none';
            });
        });
    }
}

// ---------- Modal Close on Outside Click ----------
window.onclick = (e) => {
    if (e.target.classList && e.target.classList.contains('modal')) {
        e.target.style.display = 'none';
    }
};

// ---------- Star Rating Click Handler ----------
function initStarRatingClick() {
    const starsDiv = document.getElementById('ratingStarsSelect');
    if (starsDiv) {
        starsDiv.addEventListener('click', (e) => {
            const rect = e.target.getBoundingClientRect();
            const clickX = e.clientX - rect.left;
            const starWidth = rect.width / 5;
            const rating = Math.floor(clickX / starWidth) + 1;
            updateStarsDisplay(Math.min(5, Math.max(1, rating)));
        });
    }
}

// ---------- Event Listeners Setup ----------
function setupEventListeners() {
    // Service request form
    const serviceForm = document.getElementById('serviceRequestForm');
    if (serviceForm) serviceForm.onsubmit = submitServiceRequest;
    
    // Complaint form
    const complaintForm = document.getElementById('complaintForm');
    if (complaintForm) complaintForm.onsubmit = submitComplaint;
    
    // Registration form
    const registerForm = document.getElementById('registerForm');
    if (registerForm) registerForm.onsubmit = registerProvider;
    
    // OTP buttons
    const sendOtpBtn = document.getElementById('sendOtpBtn');
    if (sendOtpBtn) sendOtpBtn.onclick = sendOTP;
    
    const verifyOtpBtn = document.getElementById('verifyOtpBtn');
    if (verifyOtpBtn) verifyOtpBtn.onclick = verifyOTP;
    
    // Verify button
    const verifyBtn = document.getElementById('verifyBtn');
    if (verifyBtn) verifyBtn.onclick = verifyProvider;
    
    // Rating submit button
    const ratingSubmitBtn = document.querySelector('#ratingModal button');
    if (ratingSubmitBtn && ratingSubmitBtn.onclick !== submitRating) {
        ratingSubmitBtn.onclick = submitRating;
    }
    
    // Close buttons
    document.querySelectorAll('.close').forEach(btn => {
        btn.onclick = () => {
            closeModal('requestModal');
            closeModal('ratingModal');
        };
    });
}

// ---------- Page Initialization ----------
document.addEventListener('DOMContentLoaded', () => {
    initGPS();
    initStarRatingClick();
    setupEventListeners();
    initSearchFilter();
    
    // Load providers only on index page
    if (document.getElementById('providersList')) {
        loadProviders();
        setInterval(loadProviders, 60000);
    }
});