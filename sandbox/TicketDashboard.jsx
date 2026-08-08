import React, { useState } from 'react';

// Pre-populated data matching backend state
const initialTickets = [
  { id: 101, title: 'Unable to reset user password', priority: 'High', status: 'Open' },
  { id: 102, title: 'Billing mismatch on invoice #884', priority: 'Medium', status: 'Open' },
  { id: 103, title: 'Request for Dark Mode support', priority: 'Low', status: 'Open' },
];

export default function TicketDashboard() {
  const [tickets, setTickets] = useState(initialTickets);

  const toggleStatus = (id) => {
    setTickets((prev) =>
      prev.map((ticket) =>
        ticket.id === id
          ? { ...ticket, status: ticket.status === 'Open' ? 'Resolved' : 'Open' }
          : ticket
      )
    );
  };

  return (
    <div style={{ padding: '24px', fontFamily: 'sans-serif', maxWidth: '800px', margin: '0 auto' }}>
      <h1 style={{ fontSize: '24px', fontWeight: 'bold', marginBottom: '16px' }}>
        Support Ticket Dashboard
      </h1>
      
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
        {tickets.map((ticket) => (
          <div
            key={ticket.id}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '16px',
              border: '1px solid #e2e8f0',
              borderRadius: '8px',
              backgroundColor: '#ffffff',
              boxShadow: '0 1px 3px rgba(0,0,0,0.05)'
            }}
          >
            <div>
              <span style={{ fontSize: '12px', color: '#64748b', fontWeight: 'bold' }}>
                #{ticket.id}
              </span>
              <h3 style={{ margin: '4px 0', fontSize: '16px', color: '#0f172a' }}>
                {ticket.title}
              </h3>
              <span style={{ fontSize: '12px', color: '#475569' }}>
                Priority: <strong>{ticket.priority}</strong>
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <span
                style={{
                  padding: '4px 12px',
                  borderRadius: '9999px',
                  fontSize: '12px',
                  fontWeight: '600',
                  backgroundColor: ticket.status === 'Resolved' ? '#dcfce7' : '#fef9c3',
                  color: ticket.status === 'Resolved' ? '#166534' : '#854d0e',
                }}
              >
                {ticket.status}
              </span>

              <button
                onClick={() => toggleStatus(ticket.id)}
                style={{
                  padding: '6px 12px',
                  fontSize: '12px',
                  cursor: 'pointer',
                  borderRadius: '4px',
                  border: '1px solid #cbd5e1',
                  backgroundColor: '#f8fafc'
                }}
              >
                Toggle Status
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
