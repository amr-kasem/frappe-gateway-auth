import frappe

from frappe_gateway_auth.provisioning import fetch_userprofile
from frappe_gateway_auth.roles import sync_roles


@frappe.whitelist()
def sync_user_roles(user_id):
	"""Webhook receiver for role sync triggered by Temporal saga.

	Accepts a user UUID, re-fetches their profile from the upstream
	/userprofile service, and diffs+syncs Frappe roles accordingly.

	Internal-only — gateway enforces access to this endpoint.
	"""
	if not user_id:
		frappe.throw("Missing user_id parameter")

	user_email = frappe.db.get_value("User", {"username": user_id}, "name")

	if not user_email:
		frappe.throw(f"No user found for UUID: {user_id}", frappe.DoesNotExistError)

	settings = frappe.get_single("Gateway Auth Settings")
	profile = fetch_userprofile(user_id, settings.userprofile_url)

	sync_roles(user_email, profile.get("roles", []))
	frappe.db.commit()

	return {"status": "ok", "user": user_email}
