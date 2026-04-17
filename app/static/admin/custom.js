document.addEventListener('DOMContentLoaded', function() {
  var currentPath = window.location.pathname;
  var isHomePage = (currentPath === '/admin' || currentPath === '/admin/');

  // 侧边栏分组菜单折叠/展开
  document.querySelectorAll('.navbar-nav .dropdown-toggle').forEach(function(toggle) {
    toggle.addEventListener('click', function(e) {
      e.preventDefault();
      var parent = this.closest('.dropdown');
      if (parent) parent.classList.toggle('open');
    });
  });

  // 非首页时自动展开当前分组
  if (!isHomePage) {
    document.querySelectorAll('.navbar-nav .dropdown-menu .nav-link').forEach(function(link) {
      var href = link.getAttribute('href');
      if (href && currentPath.startsWith(href)) {
        var dropdown = link.closest('.dropdown');
        if (dropdown) dropdown.classList.add('open');
      }
    });
  }

  // 右上角用户下拉菜单
  var userDropdown = document.getElementById('kiro-user-dropdown');
  if (userDropdown) {
    var toggle = userDropdown.querySelector('.kiro-user-toggle');
    toggle.addEventListener('click', function(e) {
      e.preventDefault();
      e.stopPropagation();
      userDropdown.classList.toggle('open');
    });

    document.addEventListener('click', function(e) {
      if (!userDropdown.contains(e.target)) {
        userDropdown.classList.remove('open');
      }
    });
  }
});
