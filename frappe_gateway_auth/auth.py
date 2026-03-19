import frappe

SKIP_PATHS = [
	"/api/method/ping",
]


def authenticate():
	"""Auth hook called by Frappe on every request.

	Reads the user UUID from the gateway-injected header, resolves it to a
	Frappe user (provisioning on first encounter), and sets frappe.session.user.

	Guards:
	- No frappe.request (background jobs, console) → skip silently
	- SKIP_PATHS (health checks) → skip silently
	- Missing header → raise AuthenticationError (gateway guarantees it)

	frappe.set_user() clears form_dict, so we preserve and restore it.
	"""
	# Not an HTTP request (background job, scheduler, console)
	if not frappe.request:
		return

	path = _get_request_path()

	for skip in SKIP_PATHS:
		if path == skip:
			return

	settings = _get_settings()
	header_name = settings.get("user_id_header") or "X-User-Id"
	user_id = frappe.request.headers.get(header_name)

	if not user_id:
		frappe.throw("Missing identity header", frappe.AuthenticationError)

	user_email = frappe.db.get_value("User", {"username": user_id}, "name")

	if not user_email:
		from frappe_gateway_auth.provisioning import provision_user

		user_email = provision_user(user_id, settings)

	# frappe.set_user() clears form_dict — preserve and restore it
	saved_form_dict = frappe.local.form_dict.copy()
	frappe.set_user(user_email)
	frappe.local.form_dict.update(saved_form_dict)


def _get_request_path():
	if frappe.form_dict.cmd:
		return f"/api/method/{frappe.form_dict.cmd}"
	return frappe.request.path


def _get_settings():
	return frappe.get_cached_value(
		"Gateway Auth Settings",
		"Gateway Auth Settings",
		["userprofile_url", "user_id_header"],
		as_dict=True,
	)
