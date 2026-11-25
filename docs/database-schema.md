# Database schema

## Database selection

The project uses Django models and migrations. Compose provisions MySQL 8.4 with `utf8mb4`. Local development and tests use SQLite unless `MYSQL_HOST` is set. Timestamps use Django's UTC-aware fields (`USE_TZ=True`).

## Implemented entities

### Accounts

- **User** (`accounts.User`): Django `AbstractUser` with unique email as `USERNAME_FIELD`; username remains unique through Django's base model.
- **Profile**: one-to-one with user; display name, bio, location, and public/connections/private visibility. Deleting a user cascades to its profile.

### Social

- **ConnectionRequest**: sender and recipient foreign keys to user, status, timestamps; unique directed pair, no-self check, and recipient/status/time index. Accepted requests represent a connection.
- **Block**: blocker and blocked user foreign keys; unique directed pair and no-self check.
- **Report**: reporter and reported-user foreign keys, category, details, created/reviewed timestamps; review/time index. Current API supports user reports only.

### Messaging

- **Conversation**: two user foreign keys; unique ordered pair, no-self check, and indexes for either participant and creation time.
- **Message**: conversation and sender foreign keys, text content (up to 4,000 characters), creation and optional read time; conversation/time index.
- **WebSocketTicket**: user foreign key, unique SHA-256 digest, expiry and creation times; expiry index. Plain ticket values are not stored.

### Communities

- **Community**: name, unique slug, description, visibility, creator foreign key, and creation time; visibility/time index. Creator deletion is protected.
- **Membership**: community and user foreign keys, owner/moderator/member role, join time; unique community/user pair, role check constraint, and community/user time indexes.
- **CommunityInvitation**: community, inviter, and nullable invitee foreign keys; pending/accepted/declined/expired/revoked status; creation, seven-day expiry, and accepted timestamps; optional SHA-256 share-token digest; unique pending key prevents duplicate outstanding direct invitations and concurrent share links. Status, self-invite, accepted-timestamp, and lookup indexes/constraints are enforced.
- **CommunityMessage**: community and sender foreign keys, content (up to 4,000 characters), and creation time; community/time index.

### Notifications

- **Notification**: recipient foreign key, nullable actor foreign key (`SET_NULL`), kind, message, creation/read timestamps; recipient/read/time index.

## Deletion and integrity behavior

User-owned profiles, connections, blocks, reports, conversations, memberships, invitations, messages, tickets, and notifications generally cascade when their user or parent is deleted. Community creator deletion is protected until the community is removed or reassigned. Notification actors are retained as null if the actor is deleted. Database constraints prevent duplicate directed connections/blocks, duplicate memberships, invalid membership roles, duplicate pending invitations/share links, duplicate direct conversations, and self-relations where defined.

## Not yet modeled

The requested separate privacy-settings table, message receipts/attachments, feed posts/comments/likes, notification preferences, audit logs, analytics aggregates, and export/deletion workflow do not exist yet. The current schema is not the full target schema from the product brief. Add future changes through model changes and reviewed Django migrations.
