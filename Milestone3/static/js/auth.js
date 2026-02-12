/**
 * AI Smart File Assistant - Authentication JavaScript
 * Handles form interactions, validation, and UI enhancements
 */

document.addEventListener('DOMContentLoaded', function() {
    initializeAuth();
});

function initializeAuth() {
    // Initialize password toggles
    initializePasswordToggles();
    
    // Initialize file upload
    initializeFileUpload();
    
    // Initialize form validation
    initializeFormValidation();
    
    // Initialize email checking
    initializeEmailCheck();
    
    // Initialize form submissions
    initializeFormSubmissions();
    
    // Auto-hide flash messages
    autoHideFlashMessages();
    
    // Initialize animations
    initializeAnimations();
}

// Password visibility toggle
function togglePassword(inputId) {
    const passwordInput = document.getElementById(inputId);
    const toggleIcon = passwordInput.parentElement.querySelector('.toggle-password');
    
    if (passwordInput.type === 'password') {
        passwordInput.type = 'text';
        toggleIcon.classList.remove('fa-eye');
        toggleIcon.classList.add('fa-eye-slash');
    } else {
        passwordInput.type = 'password';
        toggleIcon.classList.remove('fa-eye-slash');
        toggleIcon.classList.add('fa-eye');
    }
}

function initializePasswordToggles() {
    const toggleButtons = document.querySelectorAll('.toggle-password');
    toggleButtons.forEach(button => {
        button.addEventListener('click', function() {
            const input = this.parentElement.querySelector('input');
            togglePassword(input.id);
        });
    });
}

// File upload handling
function initializeFileUpload() {
    const fileInput = document.getElementById('profilePic');
    const filePreview = document.getElementById('filePreview');
    const fileUploadText = document.querySelector('.file-upload-text');
    
    if (fileInput) {
        fileInput.addEventListener('change', function(e) {
            const file = e.target.files[0];
            
            if (file) {
                // Validate file type
                const allowedTypes = ['image/png', 'image/jpg', 'image/jpeg', 'image/gif'];
                if (!allowedTypes.includes(file.type)) {
                    showNotification('Please select a valid image file (PNG, JPG, JPEG, or GIF)', 'error');
                    this.value = '';
                    return;
                }
                
                // Validate file size (16MB)
                if (file.size > 16 * 1024 * 1024) {
                    showNotification('File size must be less than 16MB', 'error');
                    this.value = '';
                    return;
                }
                
                // Show preview
                const reader = new FileReader();
                reader.onload = function(e) {
                    filePreview.innerHTML = `
                        <img src="${e.target.result}" alt="Profile Preview">
                        <p style="margin-top: 8px; font-size: 12px; color: var(--gray-600);">${file.name}</p>
                    `;
                    fileUploadText.textContent = 'Change Profile Picture';
                };
                reader.readAsDataURL(file);
            } else {
                filePreview.innerHTML = '';
                fileUploadText.textContent = 'Upload Profile Picture';
            }
        });
    }
}

// Form validation
function initializeFormValidation() {
    const passwordInput = document.getElementById('passwordInput');
    const confirmPasswordInput = document.getElementById('confirmPasswordInput');
    
    if (passwordInput) {
        passwordInput.addEventListener('input', function() {
            checkPasswordStrength(this.value);
        });
    }
    
    if (confirmPasswordInput) {
        confirmPasswordInput.addEventListener('input', function() {
            checkPasswordMatch();
        });
        
        // Also check when main password changes
        if (passwordInput) {
            passwordInput.addEventListener('input', function() {
                if (confirmPasswordInput.value) {
                    checkPasswordMatch();
                }
            });
        }
    }
}

function checkPasswordStrength(password) {
    const strengthDiv = document.getElementById('passwordStrength');
    if (!strengthDiv) return;
    
    let strength = 0;
    let feedback = [];
    
    // Check criteria
    if (password.length >= 8) strength++;
    else feedback.push('At least 8 characters');
    
    if (/[A-Z]/.test(password)) strength++;
    else feedback.push('One uppercase letter');
    
    if (/[a-z]/.test(password)) strength++;
    else feedback.push('One lowercase letter');
    
    if (/\d/.test(password)) strength++;
    else feedback.push('One number');
    
    if (/[^A-Za-z0-9]/.test(password)) strength++;
    
    const strengthLevels = ['Very Weak', 'Weak', 'Fair', 'Good', 'Strong'];
    const strengthColors = ['#ef4444', '#f59e0b', '#eab308', '#22c55e', '#10b981'];
    
    if (password.length > 0) {
        const level = Math.min(strength, 4);
        strengthDiv.innerHTML = `
            <div class="strength-bar">
                <div class="strength-fill" style="width: ${(strength / 5) * 100}%; background: ${strengthColors[level]}"></div>
            </div>
            <div class="strength-text" style="color: ${strengthColors[level]}">
                ${strengthLevels[level]}${feedback.length > 0 ? ` - Missing: ${feedback.join(', ')}` : ''}
            </div>
        `;
    } else {
        strengthDiv.innerHTML = '';
    }
}

function checkPasswordMatch() {
    const passwordInput = document.getElementById('passwordInput');
    const confirmPasswordInput = document.getElementById('confirmPasswordInput');
    const matchDiv = document.getElementById('passwordMatch');
    
    if (!passwordInput || !confirmPasswordInput || !matchDiv) return;
    
    const password = passwordInput.value;
    const confirmPassword = confirmPasswordInput.value;
    
    if (confirmPassword.length > 0) {
        if (password === confirmPassword) {
            matchDiv.innerHTML = '<div class="match-success"><i class="fas fa-check"></i> Passwords match</div>';
        } else {
            matchDiv.innerHTML = '<div class="match-error"><i class="fas fa-times"></i> Passwords do not match</div>';
        }
    } else {
        matchDiv.innerHTML = '';
    }
}

// Email availability checking
function initializeEmailCheck() {
    const emailInput = document.getElementById('emailInput');
    if (!emailInput) return;
    
    let emailTimeout;
    
    emailInput.addEventListener('input', function() {
        const email = this.value.trim();
        const statusDiv = document.getElementById('emailStatus');
        if (!statusDiv) return;
        
        clearTimeout(emailTimeout);
        
        if (email.length > 0 && email.includes('@') && email.includes('.')) {
            statusDiv.innerHTML = '<div class="email-checking"><i class="fas fa-spinner fa-spin"></i></div>';
            
            emailTimeout = setTimeout(async () => {
                try {
                    const response = await fetch('/api/check-email', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({ email: email })
                    });
                    
                    const data = await response.json();
                    
                    if (data.exists) {
                        statusDiv.innerHTML = '<div class="email-taken"><i class="fas fa-times"></i></div>';
                    } else {
                        statusDiv.innerHTML = '<div class="email-available"><i class="fas fa-check"></i></div>';
                    }
                } catch (error) {
                    console.error('Error checking email:', error);
                    statusDiv.innerHTML = '';
                }
            }, 500);
        } else {
            statusDiv.innerHTML = '';
        }
    });
}

// Form submission handling
function initializeFormSubmissions() {
    const loginForm = document.getElementById('loginForm');
    const signupForm = document.getElementById('signupForm');
    
    if (loginForm) {
        loginForm.addEventListener('submit', function(e) {
            const btn = document.getElementById('loginBtn');
            setButtonLoading(btn, true);
        });
    }
    
    if (signupForm) {
        signupForm.addEventListener('submit', function(e) {
            // Validate form before submission
            if (!validateSignupForm()) {
                e.preventDefault();
                return;
            }
            
            const btn = document.getElementById('signupBtn');
            setButtonLoading(btn, true);
        });
    }
}

function validateSignupForm() {
    const requiredFields = ['first_name', 'last_name', 'email', 'password', 'confirm_password'];
    let isValid = true;
    
    // Check required fields
    requiredFields.forEach(fieldName => {
        const field = document.querySelector(`[name="${fieldName}"]`);
        if (field && !field.value.trim()) {
            showNotification(`Please fill in the ${fieldName.replace('_', ' ')} field`, 'error');
            isValid = false;
        }
    });
    
    // Check password match
    const password = document.querySelector('[name="password"]').value;
    const confirmPassword = document.querySelector('[name="confirm_password"]').value;
    
    if (password !== confirmPassword) {
        showNotification('Passwords do not match', 'error');
        isValid = false;
    }
    
    // Check terms acceptance
    const termsCheckbox = document.getElementById('termsCheckbox');
    if (termsCheckbox && !termsCheckbox.checked) {
        showNotification('Please accept the Terms of Service and Privacy Policy', 'error');
        isValid = false;
    }
    
    return isValid;
}

function setButtonLoading(button, loading) {
    if (!button) return;
    
    if (loading) {
        button.classList.add('loading');
        button.disabled = true;
    } else {
        button.classList.remove('loading');
        button.disabled = false;
    }
}

// Notification system
function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `flash-message flash-${type}`;
    notification.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-triangle' : 'info-circle'}"></i>
        <span>${message}</span>
        <button class="close-flash" onclick="this.parentElement.remove()">
            <i class="fas fa-times"></i>
        </button>
    `;
    
    // Insert at the top of the form
    const form = document.querySelector('.auth-form');
    if (form) {
        form.insertBefore(notification, form.firstChild);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            if (notification.parentElement) {
                notification.remove();
            }
        }, 5000);
    }
}

// Auto-hide flash messages
function autoHideFlashMessages() {
    const flashMessages = document.querySelectorAll('.flash-message');
    flashMessages.forEach(message => {
        if (!message.classList.contains('flash-error')) {
            setTimeout(() => {
                if (message.parentElement) {
                    message.style.opacity = '0';
                    message.style.transform = 'translateY(-10px)';
                    setTimeout(() => message.remove(), 300);
                }
            }, 5000);
        }
    });
}

// Animation initialization
function initializeAnimations() {
    // Stagger animation for feature items
    const featureItems = document.querySelectorAll('.feature-item');
    featureItems.forEach((item, index) => {
        item.style.animationDelay = `${index * 0.2}s`;
    });
    
    // Add intersection observer for scroll animations
    if ('IntersectionObserver' in window) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('animate-in');
                }
            });
        }, {
            threshold: 0.1
        });
        
        // Observe elements that should animate on scroll
        document.querySelectorAll('.feature-item').forEach(item => {
            observer.observe(item);
        });
    }
}

// Keyboard navigation improvements
document.addEventListener('keydown', function(e) {
    // Escape key to close flash messages
    if (e.key === 'Escape') {
        const flashMessages = document.querySelectorAll('.flash-message');
        flashMessages.forEach(message => message.remove());
    }
});

// Form field enhancements
document.addEventListener('input', function(e) {
    const input = e.target;
    
    // Add 'has-value' class for styling purposes
    if (input.type === 'text' || input.type === 'email' || input.type === 'password') {
        if (input.value.trim()) {
            input.classList.add('has-value');
        } else {
            input.classList.remove('has-value');
        }
    }
});

// Prevent form resubmission on page refresh
if (window.history.replaceState) {
    window.history.replaceState(null, null, window.location.href);
}