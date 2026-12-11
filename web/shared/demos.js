/**
 * Built-in RawDiagram presets demonstrating both:
 *  1. Original auto-ordering sample (sample-raw.json)
 *  2. Full UML 2.5.1 notation showcase (all 8 message arrow types, roles, activations,
 *     combined fragments with operand dividers/guards, ignore/consider, and ref frames)
 *  3. Nested Login & Retry flow with auto lifeline placement
 */

export const BUILTIN_DEMOS = [
  {
    id: "demo-sequence-1",
    name: "1. Auto-Ordering Sample (Default)",
    raw: {
      "diagramId": "demo-sequence-1",
      "lifelines": ["A", "B", "C", "D", "E", "F"],
      "messages": [
        {
          "id": "occ1",
          "interaction": "i1",
          "sender": "A",
          "receiver": "B"
        },
        {
          "id": "occ2",
          "interaction": "i2",
          "sender": "B",
          "receiver": "F"
        },
        {
          "id": "occ3",
          "interaction": "i3",
          "sender": "C",
          "receiver": "D"
        },
        {
          "id": "occ4",
          "interaction": "i4",
          "sender": "D",
          "receiver": "E"
        },
        {
          "id": "occ5",
          "interaction": "i1",
          "sender": "A",
          "receiver": "F"
        },
        {
          "id": "occ6",
          "interaction": "i7",
          "sender": "C",
          "receiver": "E"
        }
      ],
      "fragments": [
        {
          "id": "frag_alt_1",
          "type": "alt",
          "origin": "generated",
          "messageIds": ["occ1", "occ2", "occ5"],
          "interactions": []
        },
        {
          "id": "frag_par_1",
          "type": "par",
          "origin": "generated",
          "messageIds": ["occ3", "occ4"],
          "interactions": []
        },
        {
          "id": "frag_ignore_1",
          "type": "ignore",
          "origin": "generated",
          "messageIds": ["occ3", "occ4", "occ6"],
          "interactions": ["i3", "i7"]
        },
        {
          "id": "frag_consider_1",
          "type": "consider",
          "origin": "generated",
          "messageIds": ["occ1", "occ2"],
          "interactions": ["i1", "i2"]
        }
      ]
    },
  },
  {
    id: "uml-25-showcase",
    name: "2. UML 2.5.1 Full Showcase (All 8 Arrows + Fragments + Ref)",
    raw: {
      diagramId: "uml-25-showcase",
      title: "Order Processing & Worker Lifecycle",
      showFrame: true,
      lifelines: [
        { id: "AuditBus", label: "AuditBus", role: "boundary" },
        { id: "Client", label: "Client", role: "actor" },
        { id: "Worker", label: "Worker", role: "entity" },
        { id: "Controller", label: "Controller", role: "control" },
      ],
      messages: [
        {
          id: "m_found",
          interaction: "externalTrigger",
          label: "externalTrigger(req)",
          sender: "",
          receiver: "Client",
          type: "found",
        },
        {
          id: "m_sync",
          interaction: "submitJob",
          label: "submitJob(jobId)",
          sender: "Client",
          receiver: "Controller",
          type: "synchronous",
        },
        {
          id: "m_self",
          interaction: "validatePayload",
          label: "validatePayload()",
          sender: "Controller",
          receiver: "Controller",
          type: "self",
        },
        {
          id: "m_create",
          interaction: "spawnWorker",
          label: "«create» spawn(cfg)",
          sender: "Controller",
          receiver: "Worker",
          type: "create",
        },
        {
          id: "m_async",
          interaction: "emitEvent",
          label: "emitEvent(STARTED)",
          sender: "Controller",
          receiver: "AuditBus",
          type: "asynchronous",
        },
        {
          id: "m_reply_ok",
          interaction: "accepted",
          label: "202 Accepted",
          sender: "Controller",
          receiver: "Client",
          type: "reply",
        },
        {
          id: "m_reply_err",
          interaction: "rejected",
          label: "400 Invalid",
          sender: "Controller",
          receiver: "Client",
          type: "reply",
        },
        {
          id: "m_destroy",
          interaction: "shutdown",
          label: "shutdown()",
          sender: "Controller",
          receiver: "Worker",
          type: "destroy",
        },
        {
          id: "m_lost",
          interaction: "droppedPacket",
          label: "droppedPacket()",
          sender: "AuditBus",
          receiver: "",
          type: "lost",
        },
      ],
      fragments: [
        {
          id: "frag_alt_result",
          type: "alt",
          origin: "generated",
          messageIds: ["m_reply_ok", "m_reply_err"],
          interactions: [],
          operands: [
            { guard: "valid", messageIds: ["m_reply_ok"] },
            { guard: "else", messageIds: ["m_reply_err"] },
          ],
        },
        {
          id: "frag_ignore_audit",
          type: "ignore",
          origin: "generated",
          messageIds: ["m_async"],
          interactions: ["heartbeat", "metrics"],
        },
      ],
      activations: [
        {
          id: "act_ctrl_main",
          lifeline: "Controller",
          startMessageId: "m_sync",
          endMessageId: "m_destroy",
          level: 0,
        },
        {
          id: "act_ctrl_self",
          lifeline: "Controller",
          startMessageId: "m_self",
          endMessageId: "m_self",
          level: 1,
        },
      ],
      references: [
        {
          id: "ref_metrics",
          label: "FlushAuditMetrics",
          lifelineIds: ["Controller", "AuditBus"],
          afterMessageId: "m_lost",
        },
      ],
    },
  },
  {
    id: "login-retry-flow",
    name: "3. Login & Retry Flow (Nested loop + opt + alt + ref)",
    raw: {
      diagramId: "login-retry-flow",
      title: "Login and Retry Flow",
      showFrame: true,
      lifelines: [
        { id: "UserDB", label: "UserDB", role: "database" },
        { id: "Client", label: "Client", role: "actor" },
        { id: "AuthService", label: "AuthService", role: "control" },
      ],
      messages: [
        {
          id: "m1",
          interaction: "login",
          label: "login(user, pwd)",
          sender: "Client",
          receiver: "AuthService",
          type: "synchronous",
        },
        {
          id: "m2",
          interaction: "verify",
          label: "verify(user, hash)",
          sender: "AuthService",
          receiver: "UserDB",
          type: "synchronous",
        },
        {
          id: "m3",
          interaction: "verifyResult",
          label: "ok : boolean",
          sender: "UserDB",
          receiver: "AuthService",
          type: "reply",
        },
        {
          id: "m4",
          interaction: "issueToken",
          label: "issueToken()",
          sender: "AuthService",
          receiver: "Client",
          type: "reply",
          guard: "ok",
        },
        {
          id: "m5",
          interaction: "authFailed",
          label: "raise AuthFailed",
          sender: "AuthService",
          receiver: "Client",
          type: "asynchronous",
        },
      ],
      fragments: [
        {
          id: "frag_loop_retry",
          type: "loop",
          label: "loop(1, 3)",
          guard: "retry",
          origin: "generated",
          messageIds: ["m2", "m3"],
          interactions: [],
        },
        {
          id: "frag_alt_outcome",
          type: "alt",
          origin: "generated",
          messageIds: ["m4", "m5"],
          interactions: [],
          operands: [
            { guard: "ok", messageIds: ["m4"] },
            { guard: "not ok", messageIds: ["m5"] },
          ],
        },
      ],
      activations: [
        {
          id: "act_auth",
          lifeline: "AuthService",
          startMessageId: "m1",
          endMessageId: "m5",
          level: 0,
        },
        {
          id: "act_db",
          lifeline: "UserDB",
          startMessageId: "m2",
          endMessageId: "m3",
          level: 0,
        },
      ],
      references: [
        {
          id: "ref_session",
          label: "SessionStart",
          lifelineIds: ["Client", "AuthService"],
          afterMessageId: "m5",
        },
      ],
    },
  },
];

// This fixture supplies real IDs and bindings. The viewer never invents them.
const call = (id, sender, receiver, interaction) => ({ id, sender, receiver, interaction });
export const HIERARCHY_DEMO = {
  diagramId: 'hierarchy-order', title: 'ProcessOrder',
  lifelines: ['Order', 'Payment', 'Bank'],
  messages: [
    call('m1', 'Order', 'Payment', 'validateOrder'),
    call('m2', 'Payment', 'Bank', 'checkBalance'),
    call('m3', 'Bank', 'Payment', 'checkLimit'),
    call('m4', 'Payment', 'Order', 'validated'),
  ],
  fragments: [
    { id: 'order-alt', type: 'alt', messageIds: ['m1', 'm2', 'm3', 'm4'],
      operands: [{ guard: 'valid', messageIds: ['m1', 'm2', 'm3'] }, { guard: 'otherwise', messageIds: ['m4'] }] },
    { id: 'order-par', type: 'par', parentFragmentId: 'order-alt', messageIds: ['m2', 'm3'],
      operands: [{ messageIds: ['m2'] }, { messageIds: ['m3'] }] },
  ],
  references: [{ id: 'payment-ref', label: 'ProcessPayment', targetDiagramId: 'payment',
    lifelineIds: ['Order', 'Payment', 'Bank'], participantBindings: { Processor: 'Payment', Gateway: 'Bank' },
    y: 375, x: 45, width: 900, height: 620 }],
  interactionDefinitions: {
    payment: {
      diagramId: 'payment', title: 'ProcessPayment', lifelines: ['Processor', 'Gateway'],
      messages: [call('p1', 'Processor', 'Gateway', 'requestPayment'), call('p2', 'Gateway', 'Processor', 'paymentResult')],
      references: [{ id: 'authorize-ref', label: 'AuthorizePayment', targetDiagramId: 'authorize',
        lifelineIds: ['Processor', 'Gateway'], participantBindings: { Authorizer: 'Gateway', Service: 'Processor' },
        x: 45, y: 225, width: 780, height: 380 }],
    },
    authorize: {
      diagramId: 'authorize', title: 'AuthorizePayment', lifelines: ['Authorizer', 'Service'],
      messages: [call('a1', 'Service', 'Authorizer', 'authorize'), call('a2', 'Authorizer', 'Service', 'approved')],
      fragments: [{ id: 'auth-loop', type: 'loop', messageIds: ['a1', 'a2'], guard: 'retry if needed' }],
      references: [{ id: 'bank-ref', label: 'ContactBank', targetDiagramId: 'bank',
        lifelineIds: ['Authorizer', 'Service'], participantBindings: { Bank: 'Authorizer', Client: 'Service' },
        x: 45, y: 255, width: 780, height: 280 }],
    },
    bank: {
      diagramId: 'bank', title: 'ContactBank', lifelines: ['Bank', 'Client'],
      messages: [call('b1', 'Client', 'Bank', 'checkAuthorization'), call('b2', 'Bank', 'Client', 'authorizationResult')],
    },
  },
};
BUILTIN_DEMOS.push({ id: HIERARCHY_DEMO.diagramId, name: '4. Hierarchical Order Navigation (ref, alt, par)', raw: HIERARCHY_DEMO });
