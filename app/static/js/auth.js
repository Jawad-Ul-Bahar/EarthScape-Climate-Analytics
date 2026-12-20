(function () {
  var emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

  function checkRequired(input, errEl, msg) {
    if (!input.value.trim()) {
      errEl.textContent = msg;
      return false;
    }
    errEl.textContent = '';
    return true;
  }

  function checkEmail(input, errEl) {
    var val = input.value.trim();
    if (!val) {
      errEl.textContent = 'Enter your email address.';
      return false;
    }
    if (!emailPattern.test(val)) {
      errEl.textContent = 'Enter a valid email address (for example name@earthscape.org).';
      return false;
    }
    errEl.textContent = '';
    return true;
  }

  function checkPassword(input, errEl) {
    var val = input.value;
    if (!val) {
      errEl.textContent = 'Enter a password.';
      return false;
    }
    if (val.length < 8) {
      errEl.textContent = 'Password must be at least 8 characters long.';
      return false;
    }
    errEl.textContent = '';
    return true;
  }

  var loginForm = document.getElementById('login-form');
  if (loginForm) {
    var lEmail = document.getElementById('login-email');
    var lPass = document.getElementById('login-password');
    var lEmailErr = document.getElementById('login-email-err');
    var lPassErr = document.getElementById('login-password-err');
    var lBtn = loginForm.querySelector('button[type="submit"]');

    lEmail.addEventListener('blur', function () { checkEmail(lEmail, lEmailErr); });
    lPass.addEventListener('blur', function () { checkPassword(lPass, lPassErr); });

    loginForm.addEventListener('submit', function (e) {
      var ok1 = checkEmail(lEmail, lEmailErr);
      var ok2 = checkPassword(lPass, lPassErr);
      if (!ok1 || !ok2) {
        e.preventDefault();
        return;
      }
      lBtn.disabled = true;
    });
  }

  var regForm = document.getElementById('register-form');
  if (regForm) {
    var rName = document.getElementById('reg-name');
    var rEmail = document.getElementById('reg-email');
    var rPass = document.getElementById('reg-password');
    var rConf = document.getElementById('reg-confirm');
    var rNameErr = document.getElementById('reg-name-err');
    var rEmailErr = document.getElementById('reg-email-err');
    var rPassErr = document.getElementById('reg-password-err');
    var rConfErr = document.getElementById('reg-confirm-err');
    var rBtn = regForm.querySelector('button[type="submit"]');

    function checkConfirm() {
      if (!rConf.value) {
        rConfErr.textContent = 'Repeat your password to confirm.';
        return false;
      }
      if (rConf.value !== rPass.value) {
        rConfErr.textContent = 'Passwords do not match.';
        return false;
      }
      rConfErr.textContent = '';
      return true;
    }

    rName.addEventListener('blur', function () { checkRequired(rName, rNameErr, 'Enter your full name.'); });
    rEmail.addEventListener('blur', function () { checkEmail(rEmail, rEmailErr); });
    rPass.addEventListener('blur', function () { checkPassword(rPass, rPassErr); });
    rConf.addEventListener('blur', checkConfirm);

    regForm.addEventListener('submit', function (e) {
      var ok1 = checkRequired(rName, rNameErr, 'Enter your full name.');
      var ok2 = checkEmail(rEmail, rEmailErr);
      var ok3 = checkPassword(rPass, rPassErr);
      var ok4 = checkConfirm();
      if (!ok1 || !ok2 || !ok3 || !ok4) {
        e.preventDefault();
        return;
      }
      rBtn.disabled = true;
    });
  }
})();
