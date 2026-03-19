import frappe


def sync_roles(user_email, external_roles):
	"""Sync Frappe roles for a user based on external roles and the configured mapping.

	Only adds/removes roles that appear in the mapping table. System-assigned
	roles (System Manager, All, Guest, etc.) are never touched.
	"""
	mapping = _get_role_mapping()

	target_roles = set()
	mapped_external = set()
	for row in mapping:
		mapped_external.add(row.external_role)
		if row.external_role in external_roles:
			target_roles.add(row.frappe_role)

	# Warn about unmapped roles
	unmapped = set(external_roles) - mapped_external
	for role in unmapped:
		frappe.log_error(
			title="Gateway Auth: unmapped external role",
			message=f"User: {user_email}, External role: {role}",
		)

	# Only diff against roles that exist in the mapping (managed roles).
	# Never touch roles outside the mapping scope.
	managed_roles = {row.frappe_role for row in mapping}

	current_roles = set(
		frappe.get_all(
			"Has Role",
			filters={"parent": user_email, "parenttype": "User"},
			pluck="role",
		)
	)
	current_managed = current_roles & managed_roles

	to_add = target_roles - current_managed
	to_remove = current_managed - target_roles

	user_doc = frappe.get_doc("User", user_email)

	for role in to_add:
		user_doc.append("roles", {"role": role})

	if to_remove:
		user_doc.roles = [r for r in user_doc.roles if r.role not in to_remove]

	if to_add or to_remove:
		user_doc.flags.ignore_permissions = True
		user_doc.save(ignore_permissions=True)


def _get_role_mapping():
	"""Load role mapping from Gateway Auth Settings (cached)."""
	settings = frappe.get_single("Gateway Auth Settings")
	return settings.role_mapping or []
