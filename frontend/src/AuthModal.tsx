import { LockOutlined, MailOutlined, UserOutlined } from '@ant-design/icons';
import { Alert, Form, Input, Modal, Segmented } from 'antd';
import { useState } from 'react';

import { login, register } from './api';
import { saveToken } from './auth';
import type { AuthSession } from './types';

interface AuthModalProps {
  open: boolean;
  onCancel: () => void;
  onSuccess: (session: AuthSession) => void;
}

type AuthMode = 'login' | 'register';

const MODE_OPTIONS: Array<{ label: string; value: AuthMode }> = [
  { label: '登录', value: 'login' },
  { label: '注册', value: 'register' },
];

interface AuthFormValues {
  username: string;
  password: string;
  email?: string;
  display_name?: string;
}

export function AuthModal({
  open,
  onCancel,
  onSuccess,
}: AuthModalProps) {
  const [mode, setMode] = useState<AuthMode>('login');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form] = Form.useForm<AuthFormValues>();

  function switchMode(next: AuthMode) {
    if (next === mode) return;
    setMode(next);
    setError(null);
    form.resetFields();
  }

  function cancel() {
    setError(null);
    onCancel();
  }

  async function submit(values: AuthFormValues) {
    setSubmitting(true);
    setError(null);
    try {
      const result =
        mode === 'login'
          ? await login(values.username, values.password)
          : await register({
              username: values.username,
              email: values.email ?? '',
              password: values.password,
              display_name: values.display_name,
            });
      saveToken(result.access_token);
      onSuccess({ user: result.user });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '请求失败，请稍后重试');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open={open}
      title={null}
      footer={null}
      width={420}
      onCancel={cancel}
      destroyOnHidden
      centered
    >
      <div className="auth-modal__header">
        <h2>欢迎来到安心保</h2>
        <p>登录后可使用智能顾问服务</p>
      </div>
      <Segmented<AuthMode>
        block
        value={mode}
        options={MODE_OPTIONS}
        onChange={(value) => switchMode(value)}
      />
      {error ? (
        <Alert className="auth-modal__alert" type="error" showIcon message={error} />
      ) : null}
      <Form<AuthFormValues>
        form={form}
        layout="vertical"
        onFinish={submit}
        requiredMark={false}
      >
        <Form.Item
          label="用户名"
          name="username"
          rules={[
            { required: true, message: '请输入用户名' },
            { min: 3, max: 50, message: '用户名长度需在 3-50 个字符之间' },
          ]}
        >
          <Input prefix={<UserOutlined />} size="large" placeholder="请输入用户名" />
        </Form.Item>
        {mode === 'register' ? (
          <Form.Item
            label="邮箱"
            name="email"
            rules={[
              { required: true, message: '请输入邮箱' },
              { type: 'email', message: '邮箱格式不正确' },
            ]}
          >
            <Input prefix={<MailOutlined />} size="large" placeholder="请输入邮箱" />
          </Form.Item>
        ) : null}
        <Form.Item
          label="密码"
          name="password"
          rules={[{ required: true, min: 6, message: '密码至少需要 6 位' }]}
        >
          <Input.Password prefix={<LockOutlined />} size="large" placeholder="请输入密码" />
        </Form.Item>
        {mode === 'register' ? (
          <Form.Item label="昵称（选填）" name="display_name">
            <Input size="large" placeholder="展示名称，可不填" />
          </Form.Item>
        ) : null}
        <button className="auth-submit" type="submit" disabled={submitting}>
          {submitting ? '请稍候…' : mode === 'login' ? '登录' : '注册'}
        </button>
      </Form>
    </Modal>
  );
}
