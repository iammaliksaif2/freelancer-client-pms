// Confirm before destructive actions (delete project/task/invoice).
document.querySelectorAll('form[data-confirm]').forEach(function (form) {
  form.addEventListener('submit', function (e) {
    if (!confirm(form.dataset.confirm)) e.preventDefault();
  });
});
// Live project search on the projects page.
var search = document.getElementById('project-search');
if (search) {
  search.addEventListener('input', function () {
    var q = search.value.toLowerCase();
    document.querySelectorAll('#project-table tbody tr').forEach(function (row) {
      row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  });
}
