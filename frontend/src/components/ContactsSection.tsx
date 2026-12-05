import { useEffect, useState } from "react";
import { api } from "../api";
import type { Contact, ContactInput } from "../types";

const emptyContact = (): ContactInput => ({ name: "", title: null, email: null, phone: null, linkedin_url: null });
const orNull = (v: string) => (v.trim() === "" ? null : v);

export default function ContactsSection({ applicationId }: { applicationId: number }) {
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [draft, setDraft] = useState<(ContactInput & { id?: number }) | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .contacts(applicationId)
      .then((c) => {
        if (!cancelled) setContacts(c);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load contacts");
      });
    return () => {
      cancelled = true;
    };
  }, [applicationId]);

  async function save() {
    if (!draft) return;
    setError("");
    setBusy(true);
    const { id, ...input } = draft;
    try {
      if (id === undefined) {
        const created = await api.addContact(applicationId, input);
        setContacts((c) => [...c, created]);
      } else {
        const updated = await api.updateContact(applicationId, id, input);
        setContacts((c) => c.map((x) => (x.id === id ? updated : x)));
      }
      setDraft(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the contact");
    } finally {
      setBusy(false);
    }
  }

  async function remove(contact: Contact) {
    if (!window.confirm(`Delete ${contact.name}?`)) return;
    setError("");
    try {
      await api.deleteContact(applicationId, contact.id);
      setContacts((c) => c.filter((x) => x.id !== contact.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the contact");
    }
  }

  return (
    <section className="tips contacts">
      <h3>Contacts</h3>
      <p className="muted">Recruiters and other people you spoke to for this job.</p>

      {contacts.map((c) => (
        <div className="change" key={c.id}>
          <strong>{c.name}</strong>
          {c.title && <span className="muted"> · {c.title}</span>}
          <p className="contact-links">
            {c.email && <a href={`mailto:${c.email}`}>{c.email}</a>}
            {c.phone && <a href={`tel:${c.phone.replace(/[^\d+]/g, "")}`}>{c.phone}</a>}
            {c.linkedin_url && /^https?:\/\//i.test(c.linkedin_url) && (
              <a href={c.linkedin_url} target="_blank" rel="noopener noreferrer">
                LinkedIn
              </a>
            )}
          </p>
          <div className="actions">
            <button type="button" onClick={() => setDraft({ ...c })}>
              Edit
            </button>
            <button type="button" className="danger" onClick={() => void remove(c)}>
              Delete
            </button>
          </div>
        </div>
      ))}
      {contacts.length === 0 && !draft && <p className="muted">No contacts yet.</p>}

      {draft ? (
        <div className="change form">
          <div className="grid">
            <label>
              Name *
              <input value={draft.name} maxLength={120} onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
            </label>
            <label>
              Title
              <input
                value={draft.title ?? ""}
                maxLength={120}
                placeholder="e.g. Recruiter"
                onChange={(e) => setDraft({ ...draft, title: orNull(e.target.value) })}
              />
            </label>
            <label>
              Email
              <input
                type="email"
                value={draft.email ?? ""}
                maxLength={254}
                onChange={(e) => setDraft({ ...draft, email: orNull(e.target.value) })}
              />
            </label>
            <label>
              Phone
              <input
                value={draft.phone ?? ""}
                maxLength={40}
                onChange={(e) => setDraft({ ...draft, phone: orNull(e.target.value) })}
              />
            </label>
            <label>
              LinkedIn link
              <input
                type="url"
                value={draft.linkedin_url ?? ""}
                maxLength={300}
                placeholder="https://"
                onChange={(e) => setDraft({ ...draft, linkedin_url: orNull(e.target.value) })}
              />
            </label>
          </div>
          <div className="actions">
            <span className="spacer" />
            <button type="button" onClick={() => setDraft(null)}>
              Cancel
            </button>
            <button type="button" className="primary" disabled={busy || !draft.name.trim()} onClick={() => void save()}>
              {busy ? "Saving..." : "Save contact"}
            </button>
          </div>
        </div>
      ) : (
        <button type="button" onClick={() => setDraft(emptyContact())}>
          + Add contact
        </button>
      )}

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}