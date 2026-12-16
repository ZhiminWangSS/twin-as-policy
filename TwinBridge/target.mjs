// Pass a host alias as one SSH argument. Keep the device address outside the checkout.
export const go2Target = process.env.GO2_SSH?.trim() || '';
if (go2Target && !/^(?:[\w.]+[\w.-]*@)?[a-zA-Z0-9][\w.-]*$/.test(go2Target))
  throw Error('GO2_SSH must be a host alias or user@host');
export function requireGo2() {
  if (!go2Target) throw Error('Set GO2_SSH to a trusted SSH host alias first');
  return go2Target;
}
